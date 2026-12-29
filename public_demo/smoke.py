"""Bounded local acceptance of the public API; does not send network requests."""
from fastapi.testclient import TestClient
from public_demo.server import app, CASES, digest

c=TestClient(app)
assert c.get('/').status_code==200
assert c.get('/healthz').json()=={'status':'ok','version':'2.0','mode':'public-demo','online_llm':False,'private_storage':False}
for p in ['/account','/account/setup','/library','/docs','/openapi.json','/.env','/private','/api/admin','/training','/report']:
    assert c.get(p).status_code==404,p
assert c.post('/api/run').status_code==405
assert c.get('/api/run?case=oops').status_code==422
assert c.get('/api/run',params={'question':'a'*121}).status_code==422
assert c.get('/api/run',params={'question':'a'*2000}).status_code==414
for case in CASES:
    for scope,keys in [('all',['signal','model','retrieval']),('signal',['signal']),('model',['model']),('retrieval',['retrieval'])]:
        r=c.get('/api/run',params={'case':case,'scope':scope})
        assert r.status_code==200,(case,scope,r.status_code)
        value=r.json()
        assert [s['tool'] for s in value['steps']]==keys
        for step in value['steps']:
            assert digest(value[step['tool']])==step['sha256']
        if 'model' in value:
            assert value['model']['prediction'] in value['model']['evaluation']['labels']
            assert value['model']['evaluation']['train_count']>value['model']['evaluation']['test_count']>0
        if 'signal' in value:
            assert value['signal']['points'] in (1024,4096)
        assert len(r.content)<220000
print('20 scenario/scope combinations passed, evidence SHA-256 verified, forbidden routes and methods rejected.')
assert c.get('/api/history').json()['bearing']['records']==12
assert c.get('/api/history').json()['diesel']['records']==15
