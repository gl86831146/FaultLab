"""Test public registry and synthetic fixture uploads only inside an isolated directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
import json
import numpy as np,pandas as pd
from fastapi.testclient import TestClient
from app import app
from dataset_lab import store
from workflow_lab import router as w
from report_lab.evidence import get_record,replay_signal
HEAD={'X-Local':'1'}
c=TestClient(app,base_url='http://127.0.0.1:8766')
def get(url):
    r=c.get(url,headers=HEAD);assert r.status_code==200,(r.status_code,r.text[:300]);return r.json()
def post(url,data=None,files=None,status=200):
    r=c.post(url,headers=HEAD,data=data,files=files)
    assert r.status_code==status,(url,r.status_code,r.text[:400]);return r.json()
def file(raw,name='test.csv'):return {'file':(name,raw,'application/octet-stream')}
def config(**kw):
    return {'title':'isolated test (not research data)','kind':'bearing','mode':'uniform','fs':12000,'confirmed':True,'channels':[{'id':'1','unit':'g'}],'group':'test_group','fault_label':'test fixture','provenance':'synthetic automated regression only',**kw}
def imp(raw,conf,name='test.csv',status=200):
    return post('/dataset-lab/import',{'config':json.dumps(conf)},file(raw,name),status)
def analyze(s,ch):
    return post('/signal/analyze',{'source':s,'channel':ch,'count':256,'window':128})
def run():
    old=store.DIR
    with TemporaryDirectory(dir=old.parent) as d:
        store.DIR=Path(d)
        try:
            cat=get('/dataset-lab/catalog')
            assert len(cat['records'])==31 and all(x['public'] for x in cat['records'])
            assert c.get('/dataset-lab/catalog').status_code==403
            d1=get('/dataset-lab/detail/cwru-105')
            assert d1['preview']['fs']==12000 and d1['preview']['rows']>100000 and len(d1['preview']['x'])==512
            d2=get('/dataset-lab/detail/marine-4')
            assert d2['preview']['fs'] is None and d2['preview']['interval'][1]>0
            n=512
            df=pd.DataFrame({'seconds':np.cumsum(np.where(np.arange(n)%3,.01,.02)), 'vibration':np.sin(np.arange(n)/4),'missing':np.r_[np.ones(n-1),np.nan],'text':['x']*n})
            raw=df.to_csv(index=False).encode()
            inspect=post('/dataset-lab/inspect',files=file(raw))
            assert inspect['rows']==n and inspect['columns'][0]['time_ready'] and not inspect['columns'][2]['signal_ready'] and not inspect['columns'][3]['signal_ready']
            imp(raw,config(confirmed=False),status=400)
            imp(raw,config(channels=[{'id':'2','unit':'g'}]),status=400)
            r=imp(raw,config());s=r['id']
            assert store.raw_verified(r)==raw and len(get('/dataset-lab/signal-sources')['sources'])==1
            assert get('/dataset-lab/detail/'+s)['preview']['rows']==n
            imp(raw,config(),status=400)
            a=analyze(s,'1');assert not a['timed'] and a['fs']==12000 and a['meta']['sha256']==r['sha256'] and 'fft' in a
            t=imp(raw,config(title='timestamp test',kind='diesel',mode='timestamp',time_column='0'))
            aa=analyze(t['id'],'1');assert aa['timed'] and aa['fs'] is None and 'fft' not in aa and aa['interval'][1]>aa['interval'][0]
            post('/signal/analyze',{'source':t['id'],'channel':'1','count':'256','vmd':'true'},status=400)
            imp(raw,config(mode='timestamp',time_column='1'),status=400)
            post('/dataset-lab/archive/'+s,{'archived':'true'})
            assert all(x['id']!=s for x in get('/dataset-lab/signal-sources')['sources'])
            post('/signal/analyze',{'source':s,'channel':'1','count':'256'},status=400)
            post('/dataset-lab/archive/'+s,{'archived':'false'})
            assert not analyze(s,'1')['timed']
            assert len(get('/signal/catalog')['sources'])==31
            post('/workflow/start',{'question':'test','source':s,'channel':'1','tools_json':'["signal"]'},status=400)
            f=BytesIO();df[['seconds','vibration']].to_excel(f,index=False,engine='openpyxl')
            x=imp(f.getvalue(),config(title='xlsx test'),'test.xlsx')
            assert x['format']=='xlsx' and analyze(x['id'],'1')['count']==256
            store.raw_path(r).write_bytes(b'bad')
            post('/signal/analyze',{'source':s,'channel':'1','count':'256'},status=400)
            assert c.get('/dataset-lab/detail/'+s,headers=HEAD).status_code==400
            assert c.get('/dataset-lab/detail/dataset-not-a-uuid',headers=HEAD).status_code==400
        finally:store.DIR=old
    assert replay_signal(get_record('b5b58158-6b4d-4138-b60b-7862b68342e3'))[1]=='verified'
    print('PASS — 31 public records, CSV/XLSX, quality/metadata, uniform and time-stamped analysis, duplicate protection, archive/restore, source integrity, public-only Agent, prior report replay. No test records persisted.')
if __name__=='__main__':run()
