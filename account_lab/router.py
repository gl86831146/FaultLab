"""Account boundary and personal, per-owner retrieval. No global KB mutations."""
from fastapi import APIRouter,Request,HTTPException,Form,UploadFile
from fastapi.responses import JSONResponse,FileResponse,RedirectResponse
from starlette.concurrency import run_in_threadpool
from urllib.parse import urlsplit
from pathlib import Path
from io import BytesIO
import json,time,re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from pypdf import PdfReader
import knowledge as kb
import routes
from answer_lab import generation
from . import store as s
from runtime_info import BUILD

router=APIRouter(prefix='/account')
PUBLIC={'/account','/account/status','/account/login','/account/setup'}
PERSONAL={'/account/logout','/account/paper','/account/data','/account/search','/account/ask'}
class Gate:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        req=Request(scope)
        path=scope['path']
        private=path=='/account' or path.startswith('/account/')
        async def deny(code,msg):
            if path in ('/next','/next/'):
                res=RedirectResponse('/account?next=vue',303)
            else:
                res=RedirectResponse('/account',303) if path=='/' else JSONResponse({'detail':msg},code)
            await res(scope,receive,send)
        enabled,user=await run_in_threadpool(s.identity,req.cookies.get(s.COOKIE,'')) if s.DB.exists() else (False,None)
        # A deployed instance must never fall back to the optional local account mode.
        if getattr(req.app.state,'require_account',False):
            if not enabled:
                return await JSONResponse({'detail':'请在部署终端初始化管理员。'},503)(scope,receive,send)
            if path.rstrip('/')=='/account/setup':
                return await deny(403,'已禁用网页初始化。')
        if (private or enabled) and req.method not in ('GET','HEAD'):
            origin=req.headers.get('origin')
            if (origin and urlsplit(origin).netloc!=req.headers.get('host')) or req.headers.get('sec-fetch-site')=='cross-site':
                return await deny(403,'请从本机页面操作。')
            if private and req.headers.get('x-local')!='1':return await deny(403,'请从账号页面操作。')
        if path not in PUBLIC and (enabled or private):
            if not user:return await deny(401,'请先登录。')
            if not user['owner'] and path not in PERSONAL:return await deny(403,'仅管理员可以访问原科研工作台。')
            if private and req.headers.get('x-account')!=str(user['id']):
                return await deny(409,'当前账号已切换，请刷新。')
        scope.setdefault('state',{}).update(account=user,enabled=enabled)
        async def uncached(msg):
            if msg['type']=='http.response.start' and (private or enabled):
                msg['headers']=[(k,v) for k,v in msg['headers'] if k.lower()!=b'cache-control']+[(b'cache-control',b'no-store'),(b'x-frame-options',b'DENY')]
                if path=='/account/status':
                    msg['headers'].append((b'x-faultlab-build',BUILD.encode('ascii')))
            await send(msg)
        await self.app(scope,receive,uncached)

@router.get('')
def page():return FileResponse(Path(__file__).with_name('portal.html'))

@router.get('/status')
def status(request:Request):return {'enabled':request.state.enabled,'user':request.state.account}

def sign(request,name,password,mode):
    if request.state.account:raise HTTPException(409,'请先退出当前账号。')
    if mode=='setup' and request.client.host not in ('127.0.0.1','::1','testclient'):
        raise HTTPException(403,'只能从本机初始化。')
    token=s.credentials(name,password,mode)
    res=JSONResponse({'ok':True})
    res.set_cookie(s.COOKIE,token,httponly=True,samesite='strict',secure=request.url.scheme=='https',max_age=s.TTL)
    return res

@router.post('/setup')
def setup(request:Request,name:str=Form(...),password:str=Form(...)):return sign(request,name,password,'setup')

@router.post('/login')
def login(request:Request,name:str=Form(...),password:str=Form(...)):return sign(request,name,password,'login')

@router.post('/member')
def member(request:Request,name:str=Form(...),password:str=Form(...),ai:bool=Form(False)):
    if not request.state.account['owner']:raise HTTPException(403,'仅限管理员。')
    s.credentials(name,password,'member',ai)
    return {'ok':True}

@router.post('/logout')
def logout(request:Request):
    with s.conn() as db:db.execute('DELETE FROM sessions WHERE digest=?',(s.digest(request.cookies[s.COOKIE]),))
    res=JSONResponse({'ok':True});res.delete_cookie(s.COOKIE);return res

@router.get('/data')
def data(request:Request):
    uid=request.state.account['id']
    with s.conn() as db:
        papers=[dict(x) for x in db.execute('SELECT name,created FROM papers WHERE uid=? ORDER BY id DESC',(uid,))]
        turns=[dict(x,refs=json.loads(x['refs'])) for x in db.execute('SELECT question,answer,refs,created FROM turns WHERE uid=? ORDER BY id DESC LIMIT 50',(uid,))]
    return {'papers':papers,'turns':turns}

@router.post('/paper')
def paper(request:Request,file:UploadFile):
    uid=request.state.account['id']
    name=re.split(r'[/\\]',file.filename or '')[-1][:200]
    if Path(name).suffix.lower() not in ('.pdf','.txt','.md'):raise HTTPException(400,'支持 PDF、TXT 和 Markdown。')
    raw=file.file.read(10000001)
    if len(raw)>10000000:raise HTTPException(400,'文件上限 10 MB。')
    try:
        pages=[p.extract_text() or '' for p in PdfReader(BytesIO(raw)).pages] if name.lower().endswith('.pdf') else [raw.decode('utf-8-sig')]
    except Exception:raise HTTPException(400,'文档读取失败，请上传文本型 PDF 或 UTF-8 文件。')
    if not any(t.strip() for t in pages) or sum(map(len,pages))>500000:raise HTTPException(400,'无法读取正文或超过 50 万字。')
    with s.conn() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT COUNT(*) FROM papers WHERE uid=?',(uid,)).fetchone()[0]>=30:raise HTTPException(400,'个人文献上限 30 篇。')
        try:db.execute('INSERT INTO papers(uid,name,pages,created) VALUES(?,?,?,?)',(uid,name,json.dumps(pages,ensure_ascii=False),int(time.time())))
        except s.sqlite3.IntegrityError:raise HTTPException(409,'已有同名文献，请更换文件名。')
    return {'ok':True}

def retrieve(uid,q):
    if not 1<=len(q.strip())<=500:raise HTTPException(400,'请输入 1–500 字。')
    with s.conn() as db:
        chunks=[(r['name'],n,t) for r in db.execute('SELECT name,pages FROM papers WHERE uid=? ORDER BY id',(uid,))
                for n,p in enumerate(json.loads(r['pages']),1) for t in kb.chunks(kb.clean(p))]
    if not chunks:return []
    vec=TfidfVectorizer(analyzer=kb.tokens,sublinear_tf=True,dtype=np.float32)
    try:x=vec.fit_transform(t for _,_,t in chunks)
    except ValueError:return []
    terms=[g for g in kb.groups if any(k in q.lower() if not k.isascii() else re.search(r'\b'+re.escape(k)+r'\b',q.lower()) for k in g)]
    query=q+' '+' '.join(' '.join(g) for g in terms)
    scores=(x@vec.transform([query]).T).toarray().ravel()
    out=[];seen=set()
    for i in np.argsort(-scores,kind='stable'):
        if scores[i]<.025 or len(out)==5:break
        name,page,text=chunks[i]
        if (name,page) in seen:continue
        seen.add((name,page))
        out.append(dict(name=name,title=name,page=page,text=text))
    return out

@router.post('/search')
def search(request:Request,q:str=Form(...)):return {'hits':retrieve(request.state.account['id'],q)}

@router.post('/ask')
def ask(request:Request,q:str=Form(...),consent:str=Form('')):
    user=request.state.account
    if not user['ai'] or consent!='1':raise HTTPException(403,'未获本轮 API 使用授权。')
    hits=retrieve(user['id'],q)
    if not hits:return generation.public(generation.no_evidence([]))
    if routes.offline or not routes.key():raise HTTPException(503,'DeepSeek 暂不可用。')
    try:result=generation.public(generation.generate(q,hits,'',routes.key()))
    except Exception as exc:raise HTTPException(502,routes.remote_error(exc))
    with s.conn() as db:
        db.execute('INSERT INTO turns(uid,question,answer,refs,created) VALUES(?,?,?,?,?)',
                   (user['id'],q,result['answer'],json.dumps(hits,ensure_ascii=False),int(time.time())))
    return result
