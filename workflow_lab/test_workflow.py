"""Local real-data tests; DeepSeek is stubbed (no API charge)."""
import json,tempfile
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from workflow_lab import router as w
from workflow_lab.remote import parse_plan
from unittest.mock import patch
app=FastAPI();app.include_router(w.router)
c=TestClient(app,base_url='http://127.0.0.1:8766')
h={'X-Local':'1'}
def post(path,**data):
    r=c.post('/workflow/'+path,data=data,headers=h)
    assert r.status_code==200,(path,r.status_code,r.text[:500]);return r.json()
def start(source,channel,question='Research fault detection',tools=('signal','model','refs'),vmd=False,planner='local',plan_id=''):
    return post('start',source=source,channel=channel,question=question,tools_json=json.dumps(tools),vmd=str(vmd).lower(),planner=planner,plan_id=plan_id)
def run(r):
    for s in r['steps']:
        q=post('step',run_id=r['id'],tool=s['tool'])
        assert q['state']=='done',q
        assert q['summary_sha256']==w.digest(q['output'])
        assert len(q['result_sha256'])==64
        print(r['source']['id'],q['evidence_id'],q['tool'],q['seconds'],flush=True)
    d=c.get('/workflow/history/'+r['id'],headers=h).json()
    assert all(s['state']=='done' for s in d['steps'])
    assert d['manifest']['source']['sha256'] and d['manifest']['code']
    return d

for raw in ['{"tools":["exec"],"vmd":false}','{"tools":["signal","signal"],"vmd":false}','{"tools":["signal"],"vmd":1}','{"tools":["model"],"vmd":false,"path":"C:/"}']:
    try:parse_plan(raw,'bearing')
    except ValueError:pass
    else:raise AssertionError(raw)
assert parse_plan('{"tools":["refs","signal"],"vmd":true}','diesel')=={'tools':['signal','refs'],'vmd':False}
assert c.get('/workflow/history').status_code==403
assert c.post('/workflow/plan',data={'question':'test','kind':'bearing'},headers=h).status_code==400

# Separate test archive: no synthetic records in user-facing history.
w.DIR=Path(tempfile.mkdtemp(prefix='workflow-tests-',dir=w.ROOT/'private'))
bearing=start('cwru-105','DE')
# Out-of-order execution is denied.
assert c.post('/workflow/step',headers=h,data={'run_id':bearing['id'],'tool':'refs'}).status_code==409
b=run(bearing)
assert b['steps'][0]['output']['fs']==12000 and 'fft' in b['steps'][0]['output']
assert b['steps'][1]['output']['comparison']['rows'][0][1]>0
diesel=run(start('marine-4','3'))
assert diesel['steps'][0]['output']['timed'] and 'fft' not in diesel['steps'][0]['output']
assert diesel['steps'][1]['output']['comparison']['rows']
assert len(diesel['steps'][2]['output']['hits'])>0
# A fake receipt cannot claim a real DeepSeek plan.
assert c.post('/workflow/start',headers=h,data={'question':'test','source':'cwru-105','channel':'DE','tools_json':'["refs"]','planner':'deepseek','plan_id':'fake'}).status_code==400
with patch.object(w,'remote_plan',return_value={'tools':['refs'],'vmd':False}) as fake:
    p=post('plan',question='Find bearing literature',kind='bearing',consent='1')
    assert fake.call_count==1 and p['tools']==['refs']
    actual=start('cwru-105','DE',question='Find bearing literature',tools=('refs',),planner='deepseek',plan_id=p['plan_id'])
    d=run(actual)
    assert d['planner']['type']=='deepseek'
# Tool failure is recorded honestly; other permitted steps can finish.
r=start('cwru-105','DE',tools=('signal','refs'))
with patch.object(w,'call_tool',side_effect=ValueError('test failure')):
    q=post('step',run_id=r['id'],tool='signal')
    assert q['state']=='error' and 'output' not in q
q=post('step',run_id=r['id'],tool='refs');assert q['state']=='done'
assert len(c.get('/workflow/history',headers=h).json()['runs'])==4
assert c.get('/workflow/history/not-a-uuid',headers=h).status_code==400
print('Verified real bearing + diesel, mock planner, access checks, order, errors, persistent checksums.')
