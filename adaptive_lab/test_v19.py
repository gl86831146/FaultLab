"""V1.9 isolated regression; no network or production database."""
from unittest.mock import patch
from fastapi import HTTPException
from adaptive_lab.test_dialog import client,w
from adaptive_lab import function_calls as fc,policy

def main():
    c=client()
    def post(path,data,status=200):
        r=c.post('/adaptive/'+path,data=data)
        assert r.status_code==status,(path,r.status_code,r.text[:300])
        return r.json()
    def create(goal='diagnosis'):
        return post('start',dict(source='cwru-106',channel='DE',question='Inspect fault evidence',goal=goal))
    def advance(r):return post('advance',dict(run_id=r['id']))
    def finish(r):
        for _ in range(6):
            if r['adaptive']['status']!='ready':break
            r=advance(r)
        assert r['adaptive']['status'] in ('complete','needs_review')
        assert len(r['adaptive']['decisions'])<=5
        return r
    with patch('urllib.request.urlopen',side_effect=AssertionError('no network')):
        r=create()
        assert len(r['adaptive']['forecast']['options'])==3
        r=advance(r)
        first=r['steps'][0].copy()
        # Simulate process loss after the next action was reserved and persisted.
        r=advance(r)
        s=r['steps'][-1]
        s['state']='running'
        for k in ('output','result_sha256','summary_sha256','finished','seconds'):s.pop(k,None)
        d=r['adaptive']['decisions'][-1]
        d.pop('review',None);d.pop('tool_state',None)
        r['adaptive']['status']='running';w.save(r)
        detail=c.get('/adaptive/run/'+r['id']).json()
        assert detail['adaptive']['forecast']['recoverable']
        with patch('adaptive_lab.router.source_match',return_value=False):
            post('recover',dict(run_id=r['id']),409)
        with patch('adaptive_lab.router.code_current',return_value=False):
            post('recover',dict(run_id=r['id']),409)
        r=post('recover',dict(run_id=r['id']))
        assert r['adaptive']['recovery']['preserved']==[first['evidence_id']]
        assert r['adaptive']['recovery']['interrupted']==[s['evidence_id']]
        assert r['steps'][0]==first
        post('recover',dict(run_id=r['id']),409)
        r=finish(r)
        assert r['adaptive']['status']=='needs_review'
        assert r['steps'][0]==first
        assert r['adaptive']['remote_attempts']==0
        assert len({d['evidence_id'] for d in r['adaptive']['decisions']})==len(r['adaptive']['decisions'])
        from report_lab.html_report import research_report
        from report_lab.evidence import replay_signal
        sig,state=replay_signal(r)
        assert '服务中断后仅本地恢复' in research_report(r,sig,state,[])
        diesel=finish(post('start',dict(source='marine-4',channel=w.source_info('marine-4')['channels'][0]['id'],question='Inspect diesel fault evidence',goal='diagnosis')))
        assert any(s['tool']=='signal' and policy.verified(s,w.digest) for s in diesel['steps'])
        assert any(s['tool']=='model' and policy.verified(s,w.digest) for s in diesel['steps'])
        # Retry retrieval once after a transient failure, but never after corpus mismatch.
        original=w.call_tool
        n=[0]
        def fail_once(tool,p):
            n[0]+=1
            if n[0]==1:raise HTTPException(503,'temporary failure')
            return original(tool,p)
        with patch.object(w,'call_tool',side_effect=fail_once):
            r=finish(create('literature'))
        assert n[0]==2 and r['steps'][0]['state']=='error'
        assert r['adaptive']['extras'][0]['action']=='refs_retry'
        assert policy.verified(r['adaptive']['extras'][0],w.digest)
        with patch.object(w,'call_tool',side_effect=HTTPException(409,'corpus changed')) as tool:
            r=finish(create('literature'))
            assert tool.call_count==1 and not r['adaptive']['extras']
        test=create('signal')
        test=advance(test)
        test['steps'][0]['output']['changed']=True
        test['adaptive']['status']='running';w.save(test)
        post('recover',dict(run_id=test['id']),409)
        p=fc.payload({'question':'test','source':{'kind':'bearing'},'adaptive':{'decisions':[{'source':'local-policy','review':{'signal_count':4096,'secret':'ignore'}}]}},[('refs','test')])
        assert '4096' in p['messages'][-1]['content'] and 'secret' not in p['messages'][-1]['content']
    print('PASS V1.9: forecast, interrupted recovery, preservation, duplicate and drift rejection, bounded retry, changed evidence, context filtering')

if __name__=='__main__':main()
