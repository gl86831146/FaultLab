"""Local verification. No credentials read for generation, no remote model calls."""
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from . import core
from .evaluate import evaluate
import routes
from answer_lab import generation, streaming

def test_typed_extraction():
    # Handwritten fixtures, independent from the retrieval benchmark.
    idx=SimpleNamespace(files=[dict(name='bearing.pdf',title='Bearing fixture',kind='轴承',pages=4),
                              dict(name='diesel.pdf',title='Diesel fixture',kind='柴油机',pages=4)],
        rows=[(0,1,'The inner race and BPFI have different meanings.'),
              (0,2,'The envelope spectrum is based on Hilbert transform.'),
              (0,2,'The envelope spectrum is based on Hilbert transform.'),
              (0,3,'The envelope spectrum is not based on wavelet.'),
              (1,1,'A convolutional neural network (CNN) detects misfire.'),
              (1,2,'Diesel engine based on convolutional neural network.'),
              (1,3,'Fault diagnosis method based on an improved CNN.'),
              (1,4,'卷积神经网络用于故障诊断。')])
    g=core.EvidenceGraph(idx)
    names={group[0]:i for i,group in enumerate(core.ont.GROUPS)}
    def edge(a,b,r):return names[a],names[b],r
    assert names['内圈']!=names['内圈故障特征频率']
    assert edge('内圈','内圈故障特征频率',core.CO) in g.edges
    e=edge('包络谱','希尔伯特','基于')
    assert e in g.edges and g.support(e,'轴承')=={'pages':1,'documents':1}
    assert g.support(e,'柴油机')=={'pages':0,'documents':0}
    assert edge('包络谱','小波','基于') not in g.edges
    assert edge('包络谱','小波',core.CO) in g.edges
    assert edge('柴油机','卷积神经网络','基于') not in g.edges
    assert edge('卷积神经网络','失火','检测') in g.edges
    assert edge('故障诊断','卷积神经网络','基于') in g.edges
    assert edge('卷积神经网络','故障诊断','用于') in g.edges
    assert all(o['type']!='领域术语' for o in g.options())
    result=g.explore('CNN','柴油机')
    assert all(step['evidence']['kind']=='柴油机' for path in result['paths'] for step in path)
    print('Typed graph fixtures: alias separation, negative/ambiguous relation guard, duplicate-page support, bilingual predicate, scope passed.')

def test():
    test_typed_extraction()
    idx=SimpleNamespace(files=[dict(name='fixture.pdf',title='Fixture',kind='轴承',pages=2)],
        rows=[(0,1,'Envelope spectrum is based on Hilbert transform.'),
              (0,2,'Hilbert transform is used for demodulation.')])
    g=core.EvidenceGraph(idx)
    seeds=g.seeds('包络谱','轴承')
    assert seeds and g.paths
    paths=[p for _,_,p in g.paths(seeds,'轴承')]
    assert any(len(p)==2 and p[0]['evidence']['page']!=p[1]['evidence']['page'] for p in paths)
    assert any(x['relation']!='同句共现' for p in paths for x in p)
    assert not list(g.paths(seeds,'柴油机'))
    # Test against actual stored local literature, preserving the original corpus.
    real=core.engine();old=core.engine(legacy=True)
    print('Real graph:',len(real.nodes),'nodes',len(real.edges),'edges',sum(k[2]!=core.CO for k in real.edges),'explicit candidates')
    print('Legacy graph:',len(old.nodes),'nodes',len(old.edges),'edges',sum(k[2]!=core.CO for k in old.edges),'explicit candidates')
    for edge,rows in real.edges.items():
        for row,sentence in rows.items():
            assert sentence in real.idx.rows[row][2]
            if edge[2]!=core.CO:
                match=real.matches[edge][row]
                assert match['predicate'] and match['subject_alias'] and match['object_alias']
                assert core.admissible(edge[0],edge[1],edge[2])
    for kind in ('轴承','柴油机'):
        for path in real.explore(kind,kind)['paths']:
            for step in path:
                assert step['support']['pages']>=1 and step['evidence']['kind']==kind
    for q,kind in [('轴承内圈与外圈故障的包络谱','轴承'),('柴油机微弱故障怎么检测','柴油机')]:
        results=core.search(q,kind);baseline=core.rerank.search(q,kind)
        assert results and any(h.get('graph_origin')=='graph' for h in results)
        assert [(h['name'],h['page']) for h in results[:3]]==[(h['name'],h['page']) for h in baseline[:3]]
        assert len(results)<=5 and len({(h['name'],h['page']) for h in results})==len(results)
        for h in results:
            assert h['kind']==kind
            for step in h['graph_path']:
                ev=step['evidence']
                assert ev['kind']==kind and any(ev['text'] in text and real.idx.files[d]['name']==ev['name'] and ev['page']==page for d,page,text in real.idx.rows)
    # Isolated API harness does not bypass or alter the production account gate.
    app=FastAPI();app.include_router(routes.router);app.include_router(streaming.router)
    c=TestClient(app);headers={'X-Local':'1'}
    q='轴承内圈与外圈故障的包络谱'
    resp=c.get('/search',params={'q':q,'kind':'轴承','strategy':'graph'})
    assert resp.status_code==200 and any(h.get('graph_origin')=='graph' for h in resp.json())
    body=c.get('/graphrag/graph',params={'term':'包络谱','kind':'轴承'},headers=headers)
    assert body.status_code==200 and any(len(path)==2 for path in body.json()['paths'])
    assert c.get('/graphrag/graph',params={'term':'轴承'}).status_code==403
    assert c.get('/graphrag/graph',params={'term':'轴承','kind':'invalid'},headers=headers).status_code==400
    def mock_generate(q,hits,summary,key):
        payload=generation.payload(q,hits,summary)
        assert any(h.get('graph_origin')=='graph' for h in hits)
        assert all(h['name'] in payload['messages'][1]['content'] for h in hits)
        return {'answer':'测试证据 [1]','hits':hits,'generated':True,'audit':{'state':'numbering_valid'}}
    with patch.object(routes,'offline',False),patch.object(routes,'key',return_value='test-only'),patch.object(generation,'generate',side_effect=mock_generate):
        res=c.post('/ask?strategy=graph',data={'q':q,'kind':'轴承'},headers=headers)
        assert res.status_code==200 and any(h['graph_origin']=='graph' for h in res.json()['hits'])
        def fake_events(q,hits,summary,key,stop):
            assert any(h.get('graph_origin')=='graph' for h in hits)
            yield streaming.packet('sources',hits=hits)
            yield streaming.packet('final',result={'hits':hits,'answer':'测试证据 [1]'})
        with patch.object(streaming,'events',side_effect=fake_events):
            res=c.post('/ask/stream?strategy=graph',data={'q':q,'kind':'轴承'},headers=headers)
            assert res.status_code==200 and '"graph_origin": "graph"' in res.text
    result=evaluate()
    assert result['summary']['test']['n']==12 and result['summary']['negative']['n']==3
    assert 'enhanced' in result['summary']['test']
    assert core.search('轴承包络谱','轴承')[0]['retriever']==core.LEGACY_VERSION
    assert core.search_enhanced('轴承包络谱','轴承')[0]['retriever']==core.VERSION
    print('Graph benchmark:',result['summary'])
    print('Graph traversal, scoped source provenance, RAG retrieval and mocked generation/stream API passed.')
if __name__=='__main__':test()
