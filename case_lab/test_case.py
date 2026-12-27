"""Real public-data test runs, isolated from the user's existing archives."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from case_lab import core as c
from workflow_lab import router as w
from training_lab import inference
import json,shutil
H={'X-Local':'1'}
client=TestClient(app,base_url='http://127.0.0.1:8766')
def call(method,url,status=200,**kwargs):
 r=client.request(method,url,headers=H,**kwargs);assert r.status_code==status,(url,r.status_code,r.text[:500]);return r.json()
def post(route,**data):return call('POST','/case-lab/'+route,data=data)
def create(source='cwru-105',channel='DE',model_id=''):
 return post('create',title='本地真实数据测试（隔离）',source=source,channel=channel,model_id=model_id)
def plan(cid,q,mode='auto',reuse=True):
 return post('plan',case_id=cid,question=q,mode=mode,reuse=str(reuse).lower())
def execute(x):
 return post('execute',case_id=x['id'],plan_id=x['draft']['id'])
def test():
 prod=w.DIR
 with TemporaryDirectory(dir=w.ROOT/'private') as d,patch('urllib.request.urlopen',side_effect=AssertionError('Network call forbidden during tests')):
    c.DIR=Path(d)/'cases';w.DIR=Path(d)/'workflow';w.DIR.mkdir()
    old='8efb8a69-9381-4916-87e0-978beb351b5a'
    shutil.copyfile(prod/(old+'.json'),w.DIR/(old+'.json'))
    assert client.get('/case-lab/history').status_code==403
    assert call('GET','/case-lab/history')['cases']==[]
    # Real saved model case from existing user archive; not duplicated as a new workflow.
    x=post('adopt',run_id=old,title='历史独立测试记录续接')
    cid=x['id'];assert len(x['turns'])==1 and len(x['memory'])==3
    assert x['model']['id']==w.load(old)['manifest']['saved_model']['id']
    d1=plan(cid,'结合上次信号和模型结果，检索文献说明如何进一步复核。')
    assert [(s['tool'],s['action']) for s in d1['draft']['steps']]==[('signal','reuse'),('model','reuse'),('refs','run')]
    assert '上文任务：' in d1['draft']['effective_question']
    after=execute(d1);t=after['turns'][-1];assert t['state']=='completed',t
    assert [s['state'] for s in t['steps']]==['reused','reused','done']
    assert t['steps'][0]['ref']['run_id']==old and t['steps'][1]['ref']['run_id']==old and t['steps'][2]['ref']['run_id']==t['run_id']
    assert len(w.load(t['run_id'])['steps'])==1 and w.load(t['run_id'])['steps'][0]['tool']=='refs'
    assert all(s['evidence']['verification']=='verified' for s in t['steps'])
    call('POST','/case-lab/execute',409,data={'case_id':cid,'plan_id':d1['draft']['id']})
    assert len(call('GET','/case-lab/case/'+cid)['turns'])==2
    assert len(list(w.DIR.glob('*.json')))==2
    # Review uses existing evidence only; no new workflow file.
    rv=execute(plan(cid,'回顾已有证据','review'))
    assert rv['turns'][-1]['run_id'] is None and all(s['state']=='reused' for s in rv['turns'][-1]['steps'])
    assert len(list(w.DIR.glob('*.json')))==2
    # Fresh request must not reuse; VMD requires new signal configuration.
    fresh=plan(cid,'重新计算信号','signal')
    assert fresh['draft']['steps'][0]['action']=='run'
    vmd=plan(cid,'进行 VMD','signal')
    assert vmd['draft']['vmd'] and vmd['draft']['steps'][0]['action']=='run'
    call('POST','/case-lab/execute',409,data={'case_id':cid,'plan_id':fresh['draft']['id']})
    # Archived evidence mutation is discovered at execution, not silently used.
    planned=plan(cid,'回顾已有证据','review')
    corrupt=w.load(old);corrupt['steps'][0]['output']['count']+=1;w.save(corrupt)
    call('POST','/case-lab/execute',409,data={'case_id':cid,'plan_id':planned['draft']['id']})
    assert 'signal' not in call('GET','/case-lab/case/'+cid)['memory']
    # Brand-new case on real bearing data, actual signal tool.
    bearing=create()
    b=execute(plan(bearing['id'],'分析真实振动信号','signal'))
    assert b['turns'][-1]['state']=='completed'
    ev=b['turns'][-1]['steps'][0]['evidence'];assert ev['output']['count']==4096 and ev['output']['fs']==12000
    assert execute(plan(bearing['id'],'继续回顾信号','review'))['turns'][-1]['steps'][0]['state']=='reused'
    # Simulated restart recovery: already saved real result is recovered; no new invocation.
    z=c.load(bearing['id']);t=z['turns'][0];t['state']='running';t['steps'][0].pop('ref');t['steps'][0]['state']='running';c.save(z)
    assert call('GET','/case-lab/case/'+bearing['id'])['turns'][0]['state']=='completed'
    diesel=create('marine-4','3')
    dp=plan(diesel['id'],'分析柴油机 VMD 信号','signal')
    assert not dp['draft']['vmd'] and dp['draft']['notes']
    dr=execute(dp);assert dr['turns'][-1]['steps'][0]['evidence']['output']['timed']
    # Fixed source mismatch refuses all future execution.
    z=c.load(diesel['id']);z['source_manifest']['sha256']='0'*64;c.save(z)
    call('POST','/case-lab/plan',409,data={'case_id':diesel['id'],'question':'继续','mode':'all'})
    assert len(call('GET','/case-lab/history')['cases'])==3
    print('PASS: old-model case adoption, fresh RAG + verified reuse, original references, duplicate protection, review-only, corrupted evidence refusal, real bearing/diesel signal, restart recovery, source pin.')
if __name__=='__main__':test()
