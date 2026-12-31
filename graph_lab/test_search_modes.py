"""Real local/global retrieval, provenance, scope and ask integration tests.
Online generation is mocked; no API key or external calls are required.
"""
import re
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import core, community, ontology as ont, search_modes as modes
from answer_lab import generation, streaming
import routes


def verify_step(graph,step,scope):
    ev=step['evidence']
    assert scope=='全部' or ev['kind']==scope
    names={ont.name(j):j for j in graph.nodes}
    edge=(names[step['subject']],names[step['object']],step['relation'])
    assert edge in graph.edges
    assert any(sentence==ev['text'] and graph.idx.files[d]['name']==ev['name']
               and p==ev['page'] and sentence in text
               for row,sentence in graph.edges[edge].items()
               for d,p,text in [graph.idx.rows[row]])
    assert step['support']['pages']>=1


def verify_hits(q,scope,fn,mode):
    graph=core.engine()
    hits=fn(q,scope,graph.idx)
    assert hits and len(hits)<=5
    assert len({(h['name'],h['page']) for h in hits})==len(hits)
    assert hits==fn(q,scope,graph.idx)
    ctx=modes.QueryEvidence(q,scope,graph.idx)
    keep=3 if mode=='local' else 2
    assert [(h['name'],h['page']) for h in hits[:keep]]==[(h['name'],h['page']) for h in ctx.base[:keep]]
    reports={c['id']:c for c in community.report(scope)['communities']} if mode=='global' else {}
    names={ont.name(j) for j in ctx.seeds}
    for h in hits:
        assert scope=='全部' or h['kind']==scope
        assert h['graph_mode']==mode
        assert h['retriever']==(modes.LOCAL_VERSION if mode=='local' else modes.GLOBAL_VERSION)
        original=(h['name'],h['page'],h['text'])
        assert any((graph.idx.files[d]['name'],p,text)==original or
                   (graph.idx.files[d]['name'],p,re.sub(r'[\x00-\x1f]+',' ',text).strip())==original
                   for d,p,text in graph.idx.rows)
        if h['graph_origin']=='graph':
            path=h['graph_path']
            assert mode=='local' and 1<=len(path)<=2 and path[0]['from'] in names
            for i,step in enumerate(path):
                verify_step(graph,step,scope)
                if i:assert path[i-1]['to']==step['from']
            ev=path[-1]['evidence']
            assert (h['name'],h['page'])==(ev['name'],ev['page']) and ev['text'] in h['text']
        elif h['graph_origin']=='community':
            meta=h['graph_community'];report=reports[meta['id']]
            assert mode=='global' and meta['title']==report['title']
            members={m['id'] for m in report['members']}
            assert set(meta['matched_entities'])<=members and set(meta['evidence_entities'])<=members
            step=meta['evidence']
            assert {step['subject'],step['object']}<=members
            verify_step(graph,step,scope)
            ev=step['evidence']
            assert (h['name'],h['page'])==(ev['name'],ev['page']) and ev['text'] in h['text']
        else:
            assert h['graph_origin']=='baseline'
    return hits


def test():
    local_q='如何区分轴承内圈与外圈故障的包络谱？'
    global_q='柴油机故障检测的常用技术有哪些？'
    local=verify_hits(local_q,'轴承',modes.search_local,'local')
    glob=verify_hits(global_q,'柴油机',modes.search_global,'global')
    assert any(h['graph_origin']=='graph' for h in local)
    assert len({h['graph_community']['id'] for h in glob if h.get('graph_community')})>=2
    assert any(h.get('graph_query_expansion') for h in glob)
    for fn in (modes.search_local,modes.search_global):
        assert fn('唐朝的诗人有哪些？','全部')==[]
        assert fn('轴承包络谱','通用')==[]
    # Mock LLM answer and stream, inspect the real evidence passed to
    # generation without transmitting anything or reading the configured key.
    app=FastAPI();app.include_router(routes.router);app.include_router(streaming.router)
    def fake_generate(q,hits,summary,key):
        assert hits
        content=generation.payload(q,hits,summary)['messages'][1]['content']
        assert all(h['name'] in content and h['text'] in content for h in hits)
        return {'answer':'测试引用 [1]','hits':hits,'generated':True,'audit':{'state':'numbering_valid'}}
    def fake_events(q,hits,summary,key,stop):
        assert hits
        yield streaming.packet('sources',hits=hits)
        yield streaming.packet('final',result=fake_generate(q,hits,summary,key))
    with TestClient(app) as c:
        headers={'X-Local':'1'}
        with (patch.object(routes,'offline',False),patch.object(routes,'key',return_value='mock'),
              patch.object(generation,'generate',side_effect=fake_generate),patch.object(streaming,'events',side_effect=fake_events)):
            for strategy,q,scope,origin in [('graph-local',local_q,'轴承','graph'),
                                           ('graph-global',global_q,'柴油机','community')]:
                params={'q':q,'kind':scope,'strategy':strategy}
                response=c.get('/search',params=params)
                assert response.status_code==200 and any(h['graph_origin']==origin for h in response.json())
                response=c.post('/ask?strategy='+strategy,data={'q':q,'kind':scope},headers=headers)
                assert response.status_code==200 and any(h['graph_origin']==origin for h in response.json()['hits'])
                response=c.post('/ask/stream?strategy='+strategy,data={'q':q,'kind':scope},headers=headers)
                assert response.status_code==200 and '"graph_origin": "'+origin+'"' in response.text
                assert c.get('/search',params=dict(params,kind='invalid')).status_code==400
    print('Local evidence paths, global multi-community context, scope, original pages, lexical abstention and mock QA/stream routes passed.')

if __name__=='__main__':test()
