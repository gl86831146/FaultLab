"""Offline routing regression tests using the local library and mock generation."""
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from . import auto
from adaptive_lab import router as agent
from workflow_lab import router as workflow
from answer_lab import streaming, generation
import routes

def test():
    app=FastAPI()
    app.include_router(routes.router)
    app.include_router(streaming.router)
    client=TestClient(app,headers={'X-Local':'1'})
    cases=[('如何区分轴承内圈与外圈故障的包络谱？','轴承','graph-local','cwru-106'),
           ('柴油机故障检测的常用技术有哪些？','柴油机','graph-global','marine-4'),
           ('查找柴油机失火的原文','柴油机','fusion','marine-4')]
    with (patch('urllib.request.urlopen',side_effect=AssertionError('offline')),
          patch.object(routes,'key',return_value='mock'),patch.object(routes,'offline',False)):
        for q,kind,expected,sid in cases:
            fields=dict(q=q,kind=kind)
            hits=client.get('/search',params=dict(fields,strategy='auto')).json()
            assert hits and all(h['auto_route']['actual']==expected and h['kind']==kind for h in hits)
            def fake(q,hits,summary,key):
                assert hits[0]['auto_route']['actual']==expected
                return dict(hits=hits,answer='[1]')
            def events(q,hits,summary,key,stop):
                yield streaming.packet('final',result=fake(q,hits,summary,key))
            with patch.object(generation,'generate',side_effect=fake),patch.object(streaming,'events',side_effect=events):
                assert client.post('/ask?strategy=auto',data=fields).json()['hits']==hits
                assert client.post('/ask/stream?strategy=auto',data=fields).json()['result']['hits']==hits
            # Run a real local Agent while keeping the run archive entirely in memory.
            saved={}
            def capture(record):saved[record['id']]=record
            with patch.object(workflow,'save',side_effect=capture),patch.object(agent,'record',side_effect=saved.__getitem__):
                src=workflow.source_info(sid)
                channel=src['channels'][0]['id']
                run=agent.start(question=q,source=sid,channel=channel,goal='literature',
                    model_id='',vmd=False,remote_enabled=False,consent='',x_local='1',
                    tool_mode=False,memory_id='',memory_digest='')
                result=agent.advance(run['id'],x_local='1',local_only=True,expected_step=0)
                output=result['steps'][0]['output']
                route=output['retrieval']['route']
                assert route['selected']==expected and route['count']==len(output['hits'])
                assert workflow.digest(output)==result['steps'][0]['summary_sha256']
                retry=agent.build_params(result,'refs_retry')
                assert workflow.call_tool('refs',retry)['retrieval']['route']['selected']=='fusion'
                print(expected,route['actual'],route['count'])
        assert client.get('/search',params=dict(q='唐朝的诗人有哪些？',strategy='auto')).json()==[]
        assert client.get('/search',params=dict(q='失火',kind='invalid',strategy='auto')).status_code==400
        with patch.object(auto.search_modes,'search_local',return_value=[dict(graph_origin='baseline')]):
            assert auto.run('柴油机失火')[1]['actual']=='fusion'
    print('Auto, agent, retry, no-match, fallback, mocked chat and stream passed.')

if __name__=='__main__':test()
