"""Real public data regression; test archives are isolated, never in the user history."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import numpy as np
from fastapi.testclient import TestClient
from app import app
from training_lab import store,core
from report_lab.evidence import get_record,replay_signal
HEAD={'X-Local':'1'}
c=TestClient(app,base_url='http://127.0.0.1:8766')
def req(method,url,status=200,**kwargs):
    r=c.request(method,url,headers=HEAD,**kwargs);assert r.status_code==status,(url,r.status_code,r.text[:400]);return r
def train(kind,alg,hold,window=2048):
    return req('POST','/training-lab/train',data={'kind':kind,'algorithm':alg,'hold':hold,'trees':60,'window':window,'c':1,'seed':42}).json()
def check(r,train_count,test_count):
    k=len(r['labels']);m=r['metrics'];mat=np.array(m['matrix'])
    tr=[x for x in r['split'] if x['role']=='train'];te=[x for x in r['split'] if x['role']=='test']
    assert len(tr)==train_count and len(te)==test_count
    assert not ({x['group'] for x in tr}&{x['group'] for x in te})
    assert mat.shape==(k,k) and mat.sum()==m['support']==sum(x['samples'] for x in te)
    assert m['accuracy']==mat.trace()/mat.sum()
    assert r['model_bytes']>0
    assert req('POST','/training-lab/run/'+r['id']+'/recheck').json()['verified']
    with ZipFile(BytesIO(req('GET','/training-lab/run/'+r['id']+'/export').content)) as z:
        assert z.testzip() is None and {'model.joblib','training.json','predictions.csv'}<=set(z.namelist())
        assert len(z.read('predictions.csv').decode('utf-8-sig').splitlines())==1+m['support']
    print(r['config']['kind'],r['config']['algorithm'],r['config']['hold'],'accuracy',m['accuracy'],'F1',m['macro_f1'],'train seconds',r['timing']['training_s'],flush=True)
def run():
    old=store.DIR
    with TemporaryDirectory(dir=old.parent) as d:
        store.DIR=Path(d)
        try:
            o=req('GET','/training-lab/options').json();assert len(o['bearing'])==16 and len(o['diesel'])==15
            assert c.get('/training-lab/history').status_code==403
            req('POST','/training-lab/train',400,data={'kind':'bearing','algorithm':'rf','hold':'4'})
            b=train('bearing','rf','0');check(b,12,4)
            s=train('bearing','svm','2',1024);check(s,12,4)
            d=train('diesel','rf','marine-4');check(d,14,1)
            d2=train('diesel','svm','marine-8');check(d2,14,1)
            assert len(req('GET','/training-lab/history').json()['runs'])==4
            assert d2['metrics']['per_class'][0]['recall'] is None if d2['metrics']['per_class'][0]['support']==0 else True
            m=store.path(b['id'],'.joblib');m.write_bytes(b'corrupt')
            req('POST','/training-lab/run/'+b['id']+'/recheck',400)
            req('GET','/training-lab/run/'+b['id']+'/export',400)
            req('GET','/training-lab/run/not-uuid',400)
            store.BUSY.acquire()
            try:req('POST','/training-lab/train',409,data={'kind':'bearing','hold':'0'})
            finally:store.BUSY.release()
        finally:store.DIR=old
    assert replay_signal(get_record('b5b58158-6b4d-4138-b60b-7862b68342e3'))[1]=='verified'
    print('PASS: real RF/SVM on both data types, whole-group split, saved model replay, actual predictions export, corrupt artifact rejection, local-only guard and prior report replay.')
if __name__=='__main__':run()
