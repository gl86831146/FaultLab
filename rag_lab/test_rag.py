"""Actual local corpus and route integration tests. No network or API use."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from app import app
from fastapi.testclient import TestClient
from rag_lab import retriever as r,evaluate as e
from workflow_lab import router as w
import knowledge as kb
H={'X-Local':'1'}
c=TestClient(app,base_url='http://127.0.0.1:8766')
def get(path,params=None,code=200):
    x=c.get(path,params=params,headers=H);assert x.status_code==code,(path,x.text[:400]);return x.json()
def post(path,data=None,code=200):
    x=c.post(path,data=data or {},headers=H);assert x.status_code==code,(path,x.text[:400]);return x.json()
def test():
    with TemporaryDirectory(dir=r.ROOT/'private') as d:
        p=Path(d);e.DIR=p/'evals';r.POLICY=p/'policy.json';w.DIR=p/'workflows'
        assert c.get('/rag-eval/status').status_code==403
        assert get('/rag-eval/status')['active']==r.BASE
        assert get('/rag-eval/history')['runs']==[]
        q='轴承内圈与外圈故障的包络谱'
        old=kb.index.search(q,'轴承')
        baseline=get('/search',{'q':q,'kind':'轴承'})
        assert [(x['name'],x['page']) for x in baseline]==[(x['name'],x['page']) for x in old]
        res=post('/rag-eval/run');rid=res['id']
        assert (res['files'],res['chunks'])==(10,1108)
        assert len(res['cases'])==23 and res['eligible']
        a,b=res['metrics']['test'].values()
        assert a['hit5_count']==5 and b['hit5_count']==10
        assert b['mrr5']>a['mrr5']
        assert res['metrics']['negative']['hybrid']['any_hit_count']==2
        assert get('/rag-eval/run/'+rid)['id']==rid
        post('/rag-eval/activate',{'method':'hybrid','run_id':'bogus'},400)
        assert post('/rag-eval/activate',{'method':'hybrid','run_id':rid})['active']==r.VERSION
        new=get('/search',{'q':q,'kind':'轴承'})
        assert new and all(x['retriever']==r.VERSION and x['kind']=='轴承' for x in new)
        assert len({(x['name'],x['page']) for x in new})==len(new)
        assert max(sum(x['name']==y['name'] for y in new) for x in new)<=2
        compare=get('/rag-eval/compare',{'q':q,'kind':'轴承'})
        assert compare['legacy'] and compare['hybrid']
        assert get('/search',{'q':q,'strategy':'bad'},400)
        wf=post('/workflow/start',{'source':'cwru-105','channel':'DE','question':q,'tools_json':'["refs"]','planner':'local'})
        assert wf['manifest']['retrieval']['method']==r.VERSION
        # A later strategy switch must not change this workflow's pinned strategy.
        assert post('/rag-eval/activate',{'method':'legacy'})['active']==r.BASE
        step=post('/workflow/step',{'run_id':wf['id'],'tool':'refs'})
        assert step['state']=='done',step
        assert step['output']['retrieval']==wf['manifest']['retrieval']
        assert all(x['retriever']==r.VERSION for x in step['output']['hits'])
        report=get('/report-lab/run/'+wf['id'])
        assert r.VERSION in report['html']
        post('/rag-eval/activate',{'method':'hybrid','run_id':rid})
        policy=json.loads(r.POLICY.read_text('utf8'));policy['library_sha256']='0'*64;r.POLICY.write_text(json.dumps(policy),'utf8')
        assert r.active()==r.BASE
        post('/rag-eval/activate',{'method':'hybrid','run_id':rid})
        policy=json.loads(r.POLICY.read_text('utf8'));policy['candidate_code_sha256']='0'*64;r.POLICY.write_text(json.dumps(policy),'utf8')
        assert r.active()==r.BASE
        print('Local benchmark, activation, rollback, search, workflow pinning, report and stale-policy fallback passed.')
if __name__=='__main__':test()
