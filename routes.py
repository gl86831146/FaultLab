from pathlib import Path
from io import BytesIO
import re,os
from fastapi import APIRouter,UploadFile,Form,HTTPException,Header
from pypdf import PdfReader
from dotenv import dotenv_values
import knowledge as kb

router=APIRouter()
offline=os.getenv("FAULTLAB_OFFLINE")=="1"
def remote_error(exc):
    return {401:"密钥认证失败，请运行 ConfigureKey.cmd",402:"账户余额不足",429:"请求过于频繁，请稍后再试",400:"模型或参数无效",403:"请求被拒绝"}.get(getattr(exc,"code",0),"连接超时或网络不可用，请检查网络与本机服务")

@router.post('/connection')
def connection(x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请使用本地页面')
    if offline:return {'message':'本地预览模式，仅支持离线检索。请双击 Start.cmd 使用正式服务。'}
    if not key():return {'message':'请运行 ConfigureKey.cmd 保存密钥'}
    import urllib.request as http,json
    try:
        req=http.Request("https://api.deepseek.com/models",headers={"Authorization":"Bearer "+key()})
        with http.urlopen(req,timeout=10) as r:
            available=any(x["id"]=="deepseek-flash" for x in json.load(r)["data"])
        return {"message":"身份验证通过 · deepseek-flash 可用" if available else "认证成功，但未找到 deepseek-flash"}
    except Exception as exc:return {"message":remote_error(exc)}

@router.get('/relations')
def relations(term:str='轴承'):
    idx=kb.index
    concept=next((g for g in kb.groups if g[0]==term),kb.groups[0])
    result={}
    for i,page,text in idx.rows:
        t=text.lower()
        if any(w in t for w in concept):
            result.setdefault(i,set()).add(page)
    return dict(options=[g[0] for g in kb.groups], nodes=[dict(title=idx.files[i]['title'],pages=sorted(pages)) for i,pages in sorted(result.items(),key=lambda x:-len(x[1]))])

def key():
    from configure import valid
    value = os.getenv('DEEPSEEK_API_KEY') or dotenv_values(kb.ROOT.parent/'.env',interpolate=False).get('DEEPSEEK_API_KEY')
    return value if valid(value) else None

@router.get('/library')
def library():
    idx=kb.index
    return dict(files=idx.files,chunks=len(idx.rows),ready=bool(key()),offline=offline)

@router.post('/document')
def document(file:UploadFile,kind:str=Form('通用'),x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从本地页面导入')
    raw=file.file.read(20000001)
    if len(raw)>20000000:raise HTTPException(400,'上限 20 MB')
    try:
        pages=[p.extract_text() or '' for p in PdfReader(BytesIO(raw)).pages] if file.filename.lower().endswith('.pdf') else [raw.decode('utf-8-sig')]
    except Exception:raise HTTPException(400,'请使用文本 PDF 或 UTF-8 文本')
    if not any(t.strip() for t in pages) or sum(map(len,pages))>1500000:raise HTTPException(400,'未识别文字或超过 150 万字符')
    try:kb.ingest(Path(file.filename).name,pages,kind)
    except ValueError:raise HTTPException(400,'文件已存在或无法建立索引')
    return library()

@router.get('/search')
def search(q:str,kind:str='全部',strategy:str='active'):
    from rag_lab.retriever import search as rag_search
    try:hits=rag_search(q[:500],kind,strategy)
    except ValueError as e:raise HTTPException(400,str(e)) from e
    for h in hits:
        h['text']=re.sub(r'[\x00-\x1f]+',' ',h['text']).strip()
    return hits

@router.post('/ask')
def ask(q:str=Form(),kind:str=Form('全部'),summary:str=Form(''),x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从本地页面提问')
    from answer_lab import generation as gen
    hits=search(q,kind)
    if not hits:return gen.public(gen.no_evidence(hits))
    if offline:raise HTTPException(503,"当前为离线预览。请双击 Start.cmd 打开正式平台。")
    api_key=key()
    if not api_key:raise HTTPException(400,'请在本机 .env 文件填写 DEEPSEEK_API_KEY，仍可使用本地检索。')
    try:return gen.public(gen.generate(q,hits,summary,api_key))
    except Exception as exc:raise HTTPException(502,"DeepSeek 未生成回答 · "+remote_error(exc))
