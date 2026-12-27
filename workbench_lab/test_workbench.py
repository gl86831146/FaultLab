"""Integration tests for workbench orchestration using the original APIs.
No external model calls; archive stores are isolated from the user's records."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
import json, io, zipfile
from app import app
from case_lab import core as c
from workflow_lab import router as w
from center_lab import core as center
from training_lab import inference
client=TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'})

def req(method,path,status=200,**kw):
    r=client.request(method,path,**kw)
    assert r.status_code==status,(path,r.status_code,r.text[:400])
    return r.json()

def test():
    svm='194aa4b9-1999-47b8-a55f-58b2928fabca'
    diesel='02928053-6520-4c20-9faf-b509743b3f3f'
    with TemporaryDirectory(dir=w.ROOT/'private') as t, patch('urllib.request.urlopen',side_effect=AssertionError('External network forbidden for test')):
        root=Path(t)
        with patch.object(c,'DIR',root/'cases'),patch.object(w,'DIR',root/'runs'),patch.object(center,'DIR',root/'projects'):
            catalog=req('GET','/signal/catalog')['sources'];assert len(catalog)==31
            # Catalog only offers an independently held-out model.
            assert svm in [m['id'] for m in req('GET','/workflow/models?source=cwru-106')['models']]
            assert svm not in [m['id'] for m in req('GET','/workflow/models?source=cwru-105')['models']]
            req('POST','/case-lab/create',400,data={'title':'bad','source':'cwru-105','channel':'DE','model_id':svm})
            project=req('POST','/research-center/project',data={'title':'isolated workbench integration check','status':'active'})
            a=req('POST','/case-lab/create',data={'title':'isolated bearing check','source':'cwru-106','channel':'DE','model_id':svm})
            assert not a['turns'] and a['source_current'] and a['model']['id']==svm
            pid=project['id'];cid=a['id'];path='/research-center/project/'+pid
            p=req('POST',path+'/members',data={'revision':project['revision'],'items_json':json.dumps([{'type':'case','id':cid}])})
            assert p['items']==[{'type':'case','id':cid}]
            m=req('POST','/case-lab/plan',data={'case_id':cid,'question':'综合分析信号、诊断模型、文献检索并给出复核依据。','mode':'all','reuse':'true'})
            assert [x['tool'] for x in m['draft']['steps']]==['signal','model','refs'] and all(x['action']=='run' for x in m['draft']['steps'])
            r=req('POST','/case-lab/execute',data={'case_id':cid,'plan_id':m['draft']['id']})
            assert r['turns'][-1]['state']=='completed',[(x['tool'],x['state'],x.get('error')) for x in r['turns'][-1]['steps']]
            assert all(x['evidence']['verification']=='verified' for x in r['turns'][-1]['steps'])
            run=r['turns'][-1]['run_id'];assert all(x['ref']['run_id']==run for x in r['turns'][-1]['steps'])
            assert r['memory']['signal']['evidence']['output']['fs']==12000
            assert r['memory']['model']['evidence']['output']['model_artifact']['id']==svm
            assert r['memory']['refs']['evidence']['output']['hits']
            detail=req('GET',path);assert not detail['broken'];refs={(n['ref']['type'],n['ref']['id']) for n in detail['nodes']}
            assert {('case',cid),('workflow',run),('training',svm),('data','cwru-106')}<=refs
            rev=req('POST','/case-lab/plan',data={'case_id':cid,'question':'回顾已完成的历史证据。','mode':'review','reuse':'true'})
            assert all(x['action']=='reuse' for x in rev['draft']['steps'])
            z=req('POST','/case-lab/execute',data={'case_id':cid,'plan_id':rev['draft']['id']})
            assert z['turns'][-1]['run_id'] is None and len(list(w.DIR.glob('*.json')))==1
            req('POST','/case-lab/execute',409,data={'case_id':cid,'plan_id':rev['draft']['id']})
            # Diesel configuration and timestamp-only signal plan, execution is next-stage verification.
            source=next(s for s in catalog if s['id']=='marine-4');ch=source['channels'][0]['id']
            d=req('POST','/case-lab/create',data={'title':'isolated diesel configuration','source':source['id'],'channel':ch,'model_id':diesel})
            dp=req('POST','/case-lab/plan',data={'case_id':d['id'],'question':'柴油机 VMD 和信号模型文献分析','mode':'all','reuse':'false'})
            assert dp['draft']['vmd'] is False and any('非等间隔' in n for n in dp['draft']['notes'])
            assert d['model']['id']==diesel
            out=client.get(path+'/export')
            assert out.status_code==200
            archive=zipfile.ZipFile(io.BytesIO(out.content));assert 'records/case/'+cid+'.json' in archive.namelist() and 'records/workflow/'+run+'.json' in archive.namelist()
            assert not any(x.endswith(('.joblib','.mat','.env')) for x in archive.namelist())
            print('PASS: public dataset and held-out model compatibility; real bearing signal/model/RAG, archived evidence and project reference closure; review-only without duplicate workflow; diesel configuration and time-aware plan; project export.')
if __name__=='__main__':test()
