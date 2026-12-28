"""Run only via manage.py check, in a throwaway context."""
from pathlib import Path
from unittest.mock import patch
import secrets
import sys
from fastapi.testclient import TestClient

root = Path.cwd()
assert (root / '.deployment').exists() and not (root / '.env').exists()
from container_server import app, initialize, store
assert store.DB == root / 'private' / 'accounts.sqlite3'
from routes import offline
assert offline


def client():
    return TestClient(app, base_url='http://127.0.0.1:8767',headers={'X-Local':'1'},follow_redirects=False)


def sign(c, name, pw):
    assert c.post('/account/login',data={'name':name,'password':pw}).status_code == 200
    user = c.get('/account/status').json()['user']
    c.headers['X-Account'] = str(user['id'])


def search(c, strategy):
    res = c.get('/search',params={'q':'轴承内圈','strategy':strategy})
    assert res.status_code == 200, res.text[:150]
    return res.json()


guest = client()
if len(sys.argv)>1:
    assert guest.get('/library').status_code == 401
    assert guest.get('/account/status').json() == {'enabled':True,'user':None}
    import knowledge
    assert len(knowledge.index.files)==1 and knowledge.index.search('轴承内圈')
    with store.conn() as db:
        assert db.execute('SELECT COUNT(*) FROM papers').fetchone()[0]==1
    print('通过 · 新进程重开 SQLite、向量缓存与登录保护')
    sys.exit()

assert not store.DB.exists()
assert guest.get('/library').status_code == 503
assert guest.post('/account/setup').status_code == 503
pw = secrets.token_urlsafe(24)
# Invalid names must not consume password prompts. Password retries retain the name.
from contextlib import redirect_stdout
from io import StringIO
messages=StringIO()
with patch('builtins.input',side_effect=['a','bad@name','x'*33,'owner']) as username, \
        patch('getpass.getpass',side_effect=['123',' '*12,'x'*129,pw,pw+'x',pw,pw]) as password, \
        patch.object(sys.stdin,'isatty',return_value=True),redirect_stdout(messages):
    initialize()
    initialize()
assert username.call_count==4 and password.call_count==7
assert pw not in messages.getvalue() and '两次输入不同' in messages.getvalue()
with store.conn() as db:
    assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0]==1
    assert db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]==0
print('通过 · 用户名纠错、密码长度与空白检查、两次不一致重试、已有账号保留')
assert guest.get('/').status_code == 303
assert guest.get('/library').status_code == 401
assert guest.post('/account/setup').status_code == 403
owner = client()
sign(owner,'owner',pw)
assert 'faultlab17_session' in owner.cookies
assert owner.get('/').status_code==200 and 'id="account-entry"' in owner.get('/').text
lib = owner.get('/library').json()
assert lib['offline'] and not lib['ready'] and not lib['files']
assert owner.get('/rag-eval/status').json()['chunks']==0
strategies = ('active','hybrid','fusion')
assert all(search(owner,k)==[] for k in strategies)
print('通过 · 未初始化保护、管理员登录、主页组装、空库检索')
sample = ('example.txt','轴承内圈出现冲击，包络谱可观察 BPFI 故障频率。'.encode(),'text/plain')
assert owner.post('/document', files={'file':sample}).status_code==200
for k in strategies:
    hits = search(owner,k)
    assert hits and hits[0]['name']=='example.txt', k
    assert owner.get('/search',params={'q':'燃油喷射压力','strategy':k}).json()==[], k
assert owner.post('/account/paper',files={'file':sample}).status_code==200
assert owner.post('/account/search',data={'q':'轴承'}).json()['hits']
assert owner.post('/account/member',data={'name':'member','password':pw}).status_code==200
member = client()
sign(member,'member',pw)
assert member.get('/library').status_code==403
assert not member.post('/account/search',data={'q':'轴承'}).json()['hits']
print('通过 · 首篇文献导入、三种检索、个人资料隔离')
for kind,n in [('bearing',1),('diesel',3)]:
    data=owner.post('/detect',data={'kind':kind,'fs':1024}).json()
    assert data['rows']==4096 and len(data['channels'])==n
    assert any(channel['count']>0 for channel in data['channels'])
for key in ('cwru-106','marine-4'):
    result = owner.post('/agent/run',data={'demo':key})
    assert result.status_code==200, result.text[:130]
    record = result.json()
    assert record['comparison'] and '排除' in record['split'], record['split']
    print('通过 · 公开样本',key,record['method'],record['split'])
assert owner.post('/account/logout').status_code==200
assert owner.get('/library').status_code==401
print('通过 · 轴承和柴油机模拟信号检测、退出后拦截')
