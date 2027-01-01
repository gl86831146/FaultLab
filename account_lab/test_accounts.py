from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from . import store

def main():
    def client():
        return TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'},follow_redirects=False)
    with TemporaryDirectory() as tmp,patch.object(store,'DB',Path(tmp)/'test.sqlite3'),patch('urllib.request.urlopen',side_effect=AssertionError):
        owner,member,guest=client(),client(),client()
        from runtime_info import BUILD
        assert guest.get('/account/status').headers['X-FaultLab-Build']==BUILD
        assert guest.get('/library').status_code==200
        pw='a-local-test-password'
        def auth(c,action,name):
            res=c.post('/account/'+action,data=dict(name=name,password=pw))
            assert res.status_code==200,res.text
            c.headers['X-Account']=str(c.get('/account/status').json()['user']['id'])
        auth(owner,'setup','owner')
        assert guest.get('/account/status').headers['X-FaultLab-Build']==BUILD
        assert guest.get('/').status_code==303
        assert guest.post('/account/setup',data=dict(name='steal',password=pw)).status_code==409
        assert guest.get('/library').status_code==401
        assert owner.get('/library').status_code==200
        assert owner.post('/account/member',data=dict(name='reader',password=pw)).status_code==200
        auth(member,'login','reader')
        if any(getattr(r,'name',None)=='vue_preview' for r in app.routes):
            assert owner.get('/next/').status_code==200
            for other in (guest,member):
                response=other.get('/next/')
                assert response.status_code==303 and response.headers['location']=='/account?next=vue'
                assert other.get('/next/index.html').status_code in (401,403)
        for path in ['/library','/openapi.json','/maintenance/status','/adaptive/history','/adaptive/evaluation','/adaptive/experience','/workflow/history','/research-center/projects','/search?q=x']:
            assert member.get(path).status_code==403,path
        assert member.post('/account/member',data=dict(name='no',password=pw)).status_code==403
        assert member.get('/account/data',headers={'X-Account':'1'}).status_code==409
        assert member.post('/account/search',headers={'origin':'https://example.org'},data={'q':'test'}).status_code==403
        for c,word in [(owner,'燃油滤清器堵塞'),(member,'轴承振动异常')]:
            assert c.post('/account/paper',files={'file':('paper.txt',word.encode())}).status_code==200
            hits=c.post('/account/search',data={'q':word}).json()['hits']
            assert hits and hits[0]['text']==word
        assert not member.post('/account/search',data={'q':'滤清器'}).json()['hits']
        assert member.post('/account/ask',data={'q':'轴承','consent':'1'}).status_code==403
        with patch('routes.key',return_value='dummy'),patch('routes.offline',False),patch('answer_lab.generation.generate',return_value={'answer':'参考 [1]'}):
            assert owner.post('/account/ask',data={'q':'滤清器','consent':'1'}).status_code==200
        assert not member.get('/account/data').json()['turns']
        cookie=owner.cookies[store.COOKIE]
        assert owner.post('/account/logout').status_code==200
        owner.cookies.set(store.COOKIE,cookie)
        assert owner.get('/library').status_code==401
        again=client();auth(again,'login','owner')
        assert len(again.get('/account/data').json()['turns'])==1
        assert pw.encode() not in store.DB.read_bytes()
        print('PASS setup, login, owner boundaries, isolation, history, consent, logout, stale client')
if __name__=='__main__':main()
