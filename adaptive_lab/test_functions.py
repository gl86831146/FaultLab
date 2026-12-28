"""Integration tests use mock HTTP replies, real local tools, isolated archives."""
import io,json,tempfile
from pathlib import Path
from unittest.mock import patch
from .test_dialog import client,w
from . import function_calls as fc
from report_lab.html_report import research_report
from report_lab.evidence import replay_signal

def reply(name,cid='call_1',args='{}'):
    call={'type':'function','id':cid,'function':{'name':name,'arguments':args}}
    return {'choices':[{'finish_reason':'tool_calls','message':{'tool_calls':[call]}}]}

def main():
    c=client()
    def post(path,data,expected=200):
        res=c.post('/adaptive/'+path,data=data)
        assert res.status_code==expected,res.text[:250]
        return res.json()
    def create(consent='tools-v1',expected=200):
        return post('start',dict(source='cwru-106',channel='DE',question='分析信号与模型预测及文献',goal='diagnosis',
                                 remote_enabled=True,tool_mode=True,consent=consent),expected)
    def advance(r,local=False):return post('advance',dict(run_id=r['id'],local_only=local))
    requests=[]
    def respond(req,timeout):
        body=json.loads(req.data)
        requests.append(body)
        assert 'test-secret' not in str(body) and 'cwru-106' not in str(body)
        assert timeout==20 and body['thinking']['type']=='disabled'
        names=[f['function']['name'] for f in body['tools']]
        if len(requests)==1:
            assert set(names)=={'model','signal','refs'}
            x=reply('signal')
        else:
            assert set(names)=={'model','refs'}
            msg=body['messages'][-1]
            assert msg['role']=='tool' and msg['tool_call_id']=='call_1'
            assert json.loads(msg['content'])['signal_count']==4096
            x=reply('refs','call_2')
        return io.BytesIO(json.dumps(x).encode())
    with tempfile.TemporaryDirectory(dir=w.ROOT/'private') as tmp,patch.object(w,'DIR',Path(tmp)),patch.object(fc.existing,'offline',False),patch.object(fc.existing,'key',return_value='test-secret'),patch.object(fc.request,'urlopen',side_effect=respond) as api:
        create('1',400)
        r=create()
        for _ in range(5):
            if r['adaptive']['status']!='ready':break
            r=advance(r)
        a=r['adaptive']
        assert a['status'] in ('complete','needs_review') and api.call_count==2
        assert [x['action'] for x in a['decisions']][:3]==['signal','refs','model']
        assert all(x['state']=='done' for x in r['steps'])
        sig,state=replay_signal(r)
        assert 'call_2' in research_report(r,sig,state,[])
        print('PASS: 2 mock function calls, real 4096-point feedback, 3 local tools, report')
        for bad in [reply('shell'),reply('signal',args='{"file":"x"}'),reply('refs','repeat'),reply('refs',args='[]')]:
            try:fc.validate(bad,{'signal','refs'},{'repeat'})
            except ValueError:pass
            else:raise AssertionError('unexpected call accepted')
        api.side_effect=TimeoutError('not for export')
        r=advance(create())
        assert r['adaptive']['remote_stop'] and 'not for export' not in str(r)
        r=advance(r)
        assert api.call_count==3 and r['adaptive']['remote_attempts']==1
        r=advance(create(),True)
        assert api.call_count==3 and r['adaptive']['remote_attempts']==0
        r['steps'][0]['output']['changed']=True
        w.save(r)
        assert advance(r)['adaptive']['status']=='interrupted'
        print('PASS: opt-in, invalid function and args, duplicate ID, timeout fallback, local resume, changed evidence')
if __name__=='__main__':main()
