"""No paid requests: real retrieval, mock remote response, isolated archive."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
import json
import routes
from app import app
from answer_lab import generation as g,core as a
from rag_lab import retriever as r
H={'X-Local':'1'}
c=TestClient(app,base_url='http://127.0.0.1:8766')
def req(method,path,code=200,**kwargs):
 x=c.request(method,path,headers=H,**kwargs);assert x.status_code==code,(path,x.status_code,x.text[:500]);return x.json()
def stub(f,raw,finish='stop'):
 f.return_value.__enter__.return_value.read.return_value=json.dumps({'model':g.MODEL,'choices':[{'message':{'content':raw},'finish_reason':finish}],'usage':{'prompt_tokens':250,'completion_tokens':40,'total_tokens':290}}).encode()
def test():
 hits=[{'name':'source','text':'text','page':1}]*3
 for raw,finish,state in [
   ('文献证据[1][2]','stop','numbering_valid'),('文献证据［１，２］','stop','numbering_valid'),
   ('文献证据[1][999]','stop','invalid_refs'),('文献证据[0]','stop','invalid_refs'),('文献证据[1-3]','stop','invalid_refs'),
   ('没有编号','stop','missing_refs'),('【证据不足】目前无法支持该结论。','stop','model_abstention'),
   ('【证据不足】错误编号[9]','stop','invalid_refs'),('证据[1]','length','incomplete'),('','stop','empty')]:
    _,check=g.audit(raw,hits,finish);assert check['state']==state,(raw,check)
    assert check['semantic_verified'] is False
 with TemporaryDirectory(dir=r.ROOT/'private') as d,patch('routes.key',return_value='mock-test-key'),patch('routes.offline',False),patch('urllib.request.urlopen') as f:
    a.DIR=Path(d)/'answer-evals'
    assert c.get('/answer-eval/status').status_code==403
    assert req('GET','/answer-eval/history')['runs']==[]
    x=req('POST','/answer-eval/prepare');rid=x['id']
    assert len(x['cases'])==9 and x['metrics']['generated']==0 and x['metrics']['local_no_hits']>=1 and f.call_count==0
    assert x['metrics']['reviewed']==0 and all(v is None for v in x['metrics']['human_means'].values())
    assert x['files']==10 and x['chunks']==1108
    ready=next(z for z in x['cases'] if z['state']=='ready')
    nohit=next(z for z in x['cases'] if z['state']=='local_no_hits')
    data={'run_id':rid,'case_id':ready['id']}
    req('POST','/answer-eval/generate',400,data=data)
    req('POST','/answer-eval/generate',400,data={**data,'case_id':nohit['id'],'consent':'1'})
    req('POST','/answer-eval/review',400,data={**data,'scores_json':json.dumps(dict.fromkeys(x['dimensions'],2)),'note':'test'})
    assert f.call_count==0
    stub(f,'仅用于测试的模拟答案 [1, 2]')
    result=req('POST','/answer-eval/generate',data={**data,'consent':'1'})
    assert f.call_count==1
    request=f.call_args.args[0];payload=json.loads(request.data)
    assert payload==g.payload(ready['query'],ready['hits'],'')
    assert payload['model']==g.MODEL and payload['max_tokens']==g.MAX_TOKENS
    assert ready['criteria'] not in payload['messages'][1]['content']
    result_case=next(z for z in result['cases'] if z['id']==ready['id'])
    assert result_case['state']=='generated' and result_case['result']['audit']['cited_ids']==[1,2]
    assert result_case['result']['answer'].endswith('[1][2]') and result['metrics']['generated']==1
    assert result['metrics']['reported_total_tokens']==290 and 'mock-test-key' not in json.dumps(result)
    req('POST','/answer-eval/generate',400,data={**data,'consent':'1'})
    assert f.call_count==1
    assert result['metrics']['reviewed']==0
    req('POST','/answer-eval/review',400,data={**data,'scores_json':'{}','note':'test'})
    result=req('POST','/answer-eval/review',data={**data,'scores_json':json.dumps(dict.fromkeys(x['dimensions'],1)),'note':'模拟测试记录，不是实际人工评审。'})
    assert result['metrics']['reviewed']==1 and result['metrics']['human_means']['grounding']==1
    next_case=next(z for z in result['cases'] if z['state']=='ready')
    f.side_effect=TimeoutError()
    result=req('POST','/answer-eval/generate',data={'run_id':rid,'case_id':next_case['id'],'consent':'1'})
    assert result['metrics']['failed']==1 and result['metrics']['generated']==1
    req('POST','/answer-eval/generate',400,data={'run_id':rid,'case_id':next_case['id'],'consent':'1'})
    f.side_effect=None
    stub(f,'错误编号[99]')
    live=req('POST','/ask',data={'q':ready['query'],'kind':ready['kind']})
    assert live['audit']['state']=='invalid_refs' and '暂停展示' in live['answer'] and 'raw_answer' not in live
    stub(f,'【证据不足】缺少足够相关片段。')
    live=req('POST','/ask',data={'q':ready['query'],'kind':ready['kind']})
    assert live['audit']['state']=='model_abstention' and live['answer'].startswith(g.MARK)
    stub(f,'有引用[1]')
    live=req('POST','/ask',data={'q':ready['query'],'kind':ready['kind']})
    assert live['audit']['state']=='numbering_valid' and live['generated'] and live['answer']=='有引用[1]'
    old_count=f.call_count
    live=req('POST','/ask',data={'q':nohit['query'],'kind':nohit['kind']})
    assert live['audit']['state']=='no_hits' and not live['generated'] and f.call_count==old_count
    assert req('GET','/answer-eval/run/'+rid)['metrics']['reviewed']==1
    assert req('GET','/answer-eval/history')['runs'][0]['metrics']['failed']==1
    print('PASS: citation structure, real corpus preparation, no-hit local path, explicit consent, fixed evidence, no duplicate calls, failure record, manual review, shared chat generation.')
if __name__=='__main__':test()
