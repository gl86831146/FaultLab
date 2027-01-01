"""Run with scripts/check_v20.py in an isolated context, never in the live workspace."""
from pathlib import Path
import sys,json
from unittest.mock import patch
from .test_dialog import client,w
from . import experience
from report_lab.html_report import research_report
from report_lab.evidence import replay_signal

def main():
    assert Path('.v20-test').is_file() and not Path('.env').exists()
    c=client()
    def post(path,data,code=200):
        res=c.post('/adaptive/'+path,data=data)
        assert res.status_code==code,(path,res.status_code,res.text[:300])
        return res.json()
    def fetch(path,params=None):
        res=c.get('/adaptive/'+path,params=params)
        assert res.status_code==200,res.text[:200]
        return res.json()
    def finish(r):
        for _ in range(5):
            if r['adaptive']['status']!='ready':break
            r=post('advance',{'run_id':r['id']})
        assert r['adaptive']['status'] in ('complete','needs_review')
        return r
    key=dict(source='cwru-106',channel='DE',goal='diagnosis')
    params=dict(**key,question='private test task')
    if 'seed' in sys.argv:
        assert not fetch('experience',key)['items']
        original=post('start',params)
        step={'run_id':original['id'],'expected_step':0}
        original=post('advance',step)
        post('advance',step,409)
        assert len(w.load(original['id'])['steps'])==1
        original=finish(original)
        assert len(original['steps'])==3
        print('PASS stored independent task',flush=True)
        return
    hints=fetch('experience',key)['items']
    assert len(hints)==1 and 'private test task' not in str(hints)
    h=hints[0]
    opt=dict(params,memory_id=h['id'],memory_digest=h['digest'])
    post('start',dict(opt,source='cwru-105'),409)
    post('start',dict(opt,memory_digest='wrong'),409)
    post('start',dict(opt,remote_enabled=True,consent='1'),400)
    assert not fetch('experience',dict(key,channel='other'))['items']
    assert not fetch('experience',dict(key,goal='literature'))['items']
    with patch.object(w,'call_tool',wraps=w.call_tool) as tools:
        r=finish(post('start',opt))
        assert tools.call_count>=3 and r['id']!=h['id'] and r['adaptive']['memory']==h
        assert r['adaptive']['decisions'][0]['action']==h['order'][0]
        assert h['id'] in research_report(r,*replay_signal(r),[])
    report=fetch('evaluation')
    assert report['covered']==0 and report['terminal']==2 and report['reused']==1
    assert all(x['missing']==['refs'] for x in report['rows'])
    signal=finish(post('start',dict(params,goal='signal')))
    assert experience.audit(signal)['covered']
    assert fetch('evaluation')['covered']==1
    assert report['verified']==report['actions'] and report['requests']==0
    assert 'private test task' not in str(report) and not fetch('evaluation',{'mode':'remote'})['rows']
    assert not fetch('evaluation',{'kind':'diesel'})['rows']
    assert c.get('/adaptive/evaluation?kind=bad').status_code==400
    assert c.get('/adaptive/evaluation',headers={'X-Local':'0'}).status_code==403
    original=w.load(h['id'])
    original['steps'][0]['output']['invalid']=True
    w.save(original)
    post('start',opt,409)
    report=fetch('evaluation')
    assert report['invalid']==1 and report['covered']==1
    original['adaptive']['remote_attempts']='broken'
    w.save(original)
    assert fetch('evaluation')['skipped']==1
    print('PASS memory across processes, filtering, recomputation, report, metrics and tamper rejection',flush=True)
    for kind,hold in [('bearing','1'),('diesel','marine-4')]:
        split=None
        for model in ('rf','svm'):
            res=c.post('/training-lab/train',data=dict(kind=kind,algorithm=model,hold=hold,seed=42,window=2048,trees=120,c=1))
            assert res.status_code==200,res.text[:200]
            data=res.json()
            if split is not None:assert data['split']==split
            split=data['split']
            assert {x['group'] for x in split if x['role']=='test'}.isdisjoint({x['group'] for x in split if x['role']=='train'})
            print(kind,hold,model,'accuracy',data['metrics']['accuracy'],'macro F1',data['metrics']['macro_f1'],'samples',data['metrics']['support'],'converged',data['converged'],flush=True)
    print('PASS four real training runs, identical splits within each dataset',flush=True)

if __name__=='__main__':
    with patch('urllib.request.urlopen',side_effect=AssertionError('offline only')):main()
