"""Test saved model inference, strict split guard and report integration."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import shutil,json
from fastapi.testclient import TestClient
from app import app
from workflow_lab import router as w
from training_lab import store,inference
from report_lab.evidence import replay_signal,get_record
HEAD={'X-Local':'1'}
c=TestClient(app,base_url='http://127.0.0.1:8766')
def req(method,url,status=200,**kw):
    q=c.request(method,url,headers=HEAD,**kw);assert q.status_code==status,(url,q.status_code,q.text[:500]);return q
def models(src):return req('GET','/workflow/models',params={'source':src}).json()['models']
def start(src,model,tools=['signal','model','refs'],status=200):
    return req('POST','/workflow/start',status,data={'source':src,'question':'真实公开数据模型联动验收','channel':'DE' if src.startswith('cwru-') else '3','tools_json':json.dumps(tools),'planner':'local','model_id':model}).json()
def step(r,tool):
    return req('POST','/workflow/step',data={'run_id':r['id'],'tool':tool}).json()
def run():
    original=w.DIR;train_orig=store.DIR
    rf=next(m for m in models('cwru-105') if m['config']['algorithm']=='rf')
    svm=next(m for m in models('cwru-106') if m['config']['algorithm']=='svm')
    ds=models('marine-4')[0]
    assert rf['id'] not in [m['id'] for m in models('cwru-106')]
    assert not models('cwru-107')
    assert c.get('/workflow/models?source=cwru-105').status_code==403
    with TemporaryDirectory(dir=original.parent) as d,TemporaryDirectory(dir=train_orig.parent) as md:
        w.DIR=Path(d);store.DIR=Path(md)
        try:
            old_id='b5b58158-6b4d-4138-b60b-7862b68342e3'
            shutil.copyfile(original/(old_id+'.json'),w.DIR/(old_id+'.json'))
            for r in (rf,svm,ds):
                for ext in ('.json','.joblib','.csv'):shutil.copyfile(train_orig/(r['id']+ext),store.DIR/(r['id']+ext))
            start('cwru-106',rf['id'],status=400)
            start('marine-4',rf['id'],status=400)
            start('cwru-105',rf['id'],['signal'],status=400)
            start('cwru-105','not-uuid',status=400)
            saved=[]
            for src,model in [('cwru-105',rf),('cwru-106',svm),('marine-4',ds)]:
                r=start(src,model['id'])
                assert r['manifest']['saved_model']['id']==model['id']
                for t in ('signal','model','refs'):
                    s=step(r,t);assert s['state']=='done',(src,t,s.get('error'))
                    if t=='model':
                        o=s['output'];a=o['model_artifact'];assert a['id']==model['id'] and a['source_role']=='test' and a['replay']=='verified'
                        assert a['model_sha256']==model['model_sha256'] and o['comparison']
                run_id=r['id'];saved.append(run_id)
                html=req('GET','/report-lab/run/'+run_id).json()
                assert html['replay']=='verified' and model['id'] in html['html'] and model['model_sha256'] in html['html']
                assert '保存模型独立记录混淆矩阵' in html['html']
                if src=='cwru-105':
                    with ZipFile(BytesIO(req('GET','/report-lab/run/'+run_id+'/charts').content)) as z:
                        assert 'figures/model_saved_confusion.svg' in z.namelist() and 'data/model_label_comparison.csv' in z.namelist()
                print(src,'saved model + 3 tools + report verified',flush=True)
            # Mixed archived legacy/new models: actual model names, not hard-coded RF/CNN.
            j=req('GET','/report-lab/compare',params={'ids':','.join([old_id,saved[0],saved[1]])}).json()
            assert '线性 SVM' in j['html'] and svm['id'][:8] in j['html'] and j['figures']>=2
            with ZipFile(BytesIO(req('GET','/report-lab/compare/export',params={'ids':','.join([old_id,saved[0],saved[1]])}).content)) as z:
                data=z.read('data/bearing_comparison.csv').decode('utf-8-sig');assert 'training_run_id' in data and svm['id'] in data
            # A damaged artifact after the plan is created must fail, not fall back.
            r=start('cwru-105',rf['id'],['model'])
            store.path(rf['id'],'.joblib').write_bytes(b'corrupted')
            s=step(r,'model');assert s['state']=='error' and 'SHA-256' in s['error'],s
            assert replay_signal(get_record(old_id))[1]=='verified'
        finally:w.DIR=original;store.DIR=train_orig
    print('PASS: exact heldout inference, saved artifact pin, train-group rejection, wrong type refusal, old and new HTML/ZIP/compare, corrupt model refusal.')
if __name__=='__main__':run()
