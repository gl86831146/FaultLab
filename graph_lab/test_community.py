"""Community fixtures, real-corpus provenance checks and isolated API checks."""
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import core, community, ontology as ont
import routes


def test_partition():
    # Two dense triangles connected by a weak edge, plus an isolated node.
    weights={(0,1):1.,(0,2):1.,(1,2):1.,(3,4):1.,(3,5):1.,(4,5):1.,(2,3):.08}
    groups=community.partition(range(7),weights)
    assert groups==[(0,1,2),(3,4,5),(6,)],groups
    assert community.modularity(groups,weights)>community.modularity([(i,) for i in range(7)],weights)
    assert groups==community.partition(reversed(range(7)),dict(reversed(list(weights.items()))))
    assert community.partition(range(2),{})==[(0,),(1,)]
    assert community.modularity([(0,),(1,)],{})==0.


def fixture(duplicate=False):
    files=[{'name':'bearing.pdf','title':'Bearing fixture','kind':'轴承','pages':3},
           {'name':'diesel.pdf','title':'Diesel fixture','kind':'柴油机','pages':3}]
    rows=[(0,1,'The envelope spectrum is based on Hilbert transform.'),
          (0,2,'Hilbert transform is used for demodulation.'),
          (0,3,'Envelope spectrum and demodulation.'),
          (1,1,'A convolutional neural network detects misfire.'),
          (1,2,'CNN and fuel injection fault.'),
          (1,3,'Misfire and fuel injection fault.')]
    if duplicate:rows.append(rows[0])
    return SimpleNamespace(files=files,rows=rows)


def assert_report(graph, scope, result):
    nodes,weights,pairs=community.projection(graph,scope)
    names={ont.name(j):j for j in nodes}
    assigned=[]
    assert result['scope']==scope and result['node_count']==len(nodes)
    assert result['pair_count']==len(weights)
    assert result['community_count']==len(result['communities'])
    assert result['source_graph_version']==graph.version
    assert result['library_sha256']==core.r.checksum(graph.idx)
    for rep in result['communities']:
        member_names={x['id'] for x in rep['members']}
        members={names[n] for n in member_names}
        assigned.extend(member_names)
        assert len(members)==rep['entity_count']>=2
        internal={key:pair for key,pair in pairs.items() if set(key)<=members}
        pages=set().union(*(pair['pages'] for pair in internal.values()))
        assert rep['pages']==len(pages)
        assert rep['documents']==len({d for d,_ in pages})
        assert rep['pair_count']==len(internal)
        assert rep['explicit_count']==sum(edge[2]!=core.CO for pair in internal.values() for edge in pair['witnesses'])
        seen=set()
        assert 1<=len(rep['evidence'])<=3
        for hit in rep['evidence']:
            source=hit['source'];key=(source['name'],source['page'])
            assert key not in seen;seen.add(key)
            assert scope=='全部' or source['kind']==scope
            matching_rows={row for row,(d,p,text) in enumerate(graph.idx.rows)
                           if graph.idx.files[d]['name']==source['name'] and p==source['page'] and source['text'] in text}
            assert matching_rows
            assert set(hit['terms'])<=member_names
            for rel in hit['relations']:
                a,b=names[rel['subject']],names[rel['object']]
                assert a in members and b in members
                edge=(a,b,rel['relation'])
                assert rel['candidate']==(edge[2]!=core.CO)
                assert any(row in matching_rows and sentence==source['text']
                           for row,sentence in graph.edges[edge].items())
    assert len(assigned)==len(set(assigned))==result['assigned_count']
    assert set(assigned).isdisjoint(result['ungrouped'])
    assert set(assigned)|set(result['ungrouped'])==set(names)
    assert -1<=result['modularity']<=1


def test():
    test_partition()
    g=core.EvidenceGraph(fixture())
    duplicated=core.EvidenceGraph(fixture(True))
    assert community.projection(g,'全部')[1]==community.projection(duplicated,'全部')[1]
    result=community.build(g)
    assert result['community_count']==2,result
    assert_report(g,'全部',result)
    assert community.build(g)==result
    for scope in ('轴承','柴油机','通用'):
        assert_report(g,scope,community.build(g,scope))
    assert community.build(g,'通用')['community_count']==0
    # Cache must invalidate when an index instance is replaced (as in ingest).
    first=fixture(); second=fixture()
    old=community.report('全部',first)
    assert old is community.report('全部',first)
    second.rows.append((1,3,'A diesel engine uses vibration signals.'))
    new=community.report('全部',second)
    assert old is not new and old['library_sha256']!=new['library_sha256']
    # Real literature, scoped provenance and determinism, no remote inference.
    real=core.engine()
    for scope in community.SCOPES:
        data=community.report(scope)
        assert_report(real,scope,data)
        assert data==community.build(real,scope)
        print(scope, data['community_count'],'themes',data['assigned_count'],'/',data['node_count'],'entities, modularity',data['modularity'])
    # Isolated API harness: production account Gate remains untouched.
    app=FastAPI();app.include_router(routes.router)
    with TestClient(app) as client:
        assert client.get('/graphrag/communities').status_code==403
        assert client.get('/graphrag/communities',params={'kind':'invalid'},headers={'X-Local':'1'}).status_code==400
        for scope in community.SCOPES:
            response=client.get('/graphrag/communities',params={'kind':scope},headers={'X-Local':'1'})
            assert response.status_code==200
            assert response.json()==community.report(scope)
    print('Passed deterministic modularity, scope, duplicate-page, cache, exact-source and API checks.')

if __name__=='__main__':test()
