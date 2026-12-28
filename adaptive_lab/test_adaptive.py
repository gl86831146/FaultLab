
from pathlib import Path
import tempfile
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from workflow_lab import router as w
from adaptive_lab import policy,remote
from report_lab.html_report import research_report
from report_lab.evidence import replay_signal

def main():
    c=TestClient(app,base_url='http://127.0.0.1:8766')
    headers={'X-Local':'1'}
    def post(path,fields):
        p=c.post('/adaptive/'+path,headers=headers,data=fields)
        assert p.status_code==200,p.text
        return p.json()
    def create(source,goal='diagnosis',remote_enabled=False):
        src=w.source_info(source)
        models=w.saved_inference.compatible(source)
        channel=next((ch['id'] for ch in src['channels'] if 'Compressor Filter Loss' in ch['label']),src['channels'][0]['id'])
        return post('start',{'question':'Inspect fault evidence and limitations','source':source,'channel':channel,'goal':goal,
            'model_id':models[0]['id'] if goal=='diagnosis' and models else '', 'remote_enabled':remote_enabled,'consent':'1' if remote_enabled else ''})
    def finish(r):
        for _ in range(6):
            if r['adaptive']['status']!='ready':break
            r=post('advance',{'run_id':r['id']})
        assert r['adaptive']['status'] in ('complete','needs_review'),r['adaptive']
        assert len(r['adaptive']['decisions'])<=5
        assert all(s['state']=='done' and policy.verified(s,w.digest) for s in r['steps']+r['adaptive']['extras'])
        return r
    with tempfile.TemporaryDirectory(dir=w.ROOT/'private') as tmp,patch.object(w,'DIR',Path(tmp)),patch('urllib.request.urlopen',side_effect=AssertionError('no external network')):
        bearing=finish(create('cwru-106'))
        diesel=finish(create('marine-4'))
        assert [s['action'] for s in diesel['adaptive']['extras']]==['signal_check']
        for r in [bearing,diesel]:
            signal,state=replay_signal(r);assert state=='verified'
            html=research_report(r,signal,state,[])
            assert 'evidence-loop-v1' in html and 'SHA-256' in html and r['id'] in html
            print(r['source']['id'],r['adaptive']['status'],[d['action'] for d in r['adaptive']['decisions']],flush=True)
        with patch.object(remote,'choose',return_value='refs') as adviser:
            r=finish(create('cwru-106',remote_enabled=True))
            assert adviser.call_count==1 and r['adaptive']['remote_attempts']==1 and r['adaptive']['decisions'][1]['source']=='deepseek'
        orig=w.call_tool
        calls=[]
        def force_empty(tool,p):
            calls.append(tool)
            if tool=='refs' and calls.count('refs')==1:return {'query':p['q'],'hits':[],'retrieval':p.get('retrieval')}
            return orig(tool,p)
        with patch.object(w,'call_tool',side_effect=force_empty):
            r=finish(create('cwru-106','literature'))
            assert [d['action'] for d in r['adaptive']['decisions']]==['refs','refs_retry']
        assert c.post('/adaptive/start',headers=headers,data={'question':'test','source':'cwru-106','channel':'DE','remote_enabled':'true'}).status_code==400
        try:remote.validate('{"action":"shell"}',['signal','refs']);raise AssertionError('invalid remote decision accepted')
        except ValueError:pass
        bad=create('cwru-106','signal')
        with patch('adaptive_lab.router.source_match',return_value=False):
            assert post('advance',{'run_id':bad['id']})['adaptive']['status']=='interrupted'
        assert c.get('/adaptive/history',headers=headers).status_code==200
        assert c.post('/workflow/step',headers=headers,data={'run_id':bearing['id'],'tool':'signal'}).status_code==409
    print('PASS: real public bearing/diesel, evidence verification, dynamic segment and query, plan validation, mock remote decision, interruption and historical report',flush=True)
if __name__=='__main__':main()
