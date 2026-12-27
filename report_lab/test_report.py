"""Regression checks on real public-data workflows, isolated from existing archives."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import json,shutil
from fastapi.testclient import TestClient
from app import app
from workflow_lab import router as w
from report_lab.evidence import replay_signal
HEAD={'X-Local':'1'}
EXISTING='b5b58158-6b4d-4138-b60b-7862b68342e3'

def start(source,channel,question,vmd=False):
    r=w.start(question,source,channel,'["signal","model","refs"]',vmd,'local','',x_local='1')
    for tool in ['signal','model','refs']:
        s=w.step(r['id'],tool,x_local='1')
        assert s['state']=='done',s
    return w.load(r['id'])

def get(c,url):
    r=c.get(url,headers=HEAD)
    assert r.status_code==200,(r.status_code,r.text[:1000])
    return r

def test():
    prod=w.DIR
    with TemporaryDirectory(dir=prod.parent) as d:
        w.DIR=Path(d)
        try:
            shutil.copyfile(prod/(EXISTING+'.json'),w.DIR/(EXISTING+'.json'))
            c=TestClient(app,base_url="http://127.0.0.1:8766")
            assert c.get('/report-lab/run/'+EXISTING).status_code==403
            normal=start('cwru-97','DE','科研报告对照演示：公开正常轴承记录，实际运行信号、模型和 RAG。')
            diesel=start('marine-4','3','科研报告测试：公开柴油机不等间隔数据。')
            for r,n in [(w.load(EXISTING),5),(normal,5),(diesel,2)]:
                run=r['id'];j=get(c,'/report-lab/run/'+run).json()
                assert j['replay']=='verified',(run,j['replay'])
                assert j['figures']==n,(run,j['figures'])
                assert 'data:image/png;base64,' in j['html'] and 'SHA-256' in j['html']
                if run==EXISTING or run==diesel['id']:
                    with ZipFile(BytesIO(get(c,'/report-lab/run/'+run+'/charts').content)) as z:
                        assert z.testzip() is None
                        assert sum(x.endswith('.svg') for x in z.namelist())==n
                        assert 'data/wave.csv' in z.namelist() and 'manifest.json' in z.namelist()
                        assert ('data/fft.csv' in z.namelist())==(r['source']['kind']=='bearing')
                        assert z.read(next(x for x in z.namelist() if x.endswith('.png'))).startswith(b'\x89PNG')
            ids=EXISTING+','+normal['id']
            j=get(c,'/report-lab/compare?ids='+ids).json()
            assert j['groups']==1 and j['figures']==2,j.keys()
            with ZipFile(BytesIO(get(c,'/report-lab/compare/export?ids='+ids).content)) as z:
                assert 'comparison.html' in z.namelist() and 'data/signal_comparison.csv' in z.namelist() and z.testzip() is None
            mix=get(c,'/report-lab/compare?ids='+EXISTING+','+diesel['id']).json()
            assert mix['groups']==0 and mix['figures']==0
            assert c.get('/report-lab/compare?ids='+EXISTING+','+EXISTING,headers=HEAD).status_code==400
            a=w.load(EXISTING);a['steps'][0]['output']['count']+=1;w.save(a)
            j=get(c,'/report-lab/run/'+EXISTING).json()
            assert j['replay']=='mismatch' and j['figures']==1
            a=w.load(normal['id']);a['steps'][0]['result_sha256']='0'*64;w.save(a)
            assert replay_signal(a)[1]=='result_changed'
        finally:w.DIR=prod
    # Keep the real normal-record run for the user to compare, not the deliberately corrupted test copy.
    if not any('科研报告对照演示' in x['question'] for x in w.history('1')['runs']):w.save(normal)
    print('PASS: real bearing/diesel replay, HTML, PNG/SVG/CSV ZIP, compatible/mixed comparison, local guard, duplicate rejection, corruption. Normal demonstration:',normal['id'])
if __name__=='__main__':test()

