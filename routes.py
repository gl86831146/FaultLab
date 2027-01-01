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
    import socket,ssl
    from urllib.error import URLError
    code=getattr(exc,'code',None)
    if code:
        detail={401:'密钥认证失败，请检查本机配置',402:'账户余额不足',429:'请求过于频繁，请稍后再试',400:'模型或请求参数无效',403:'服务拒绝访问，请核对网络及账户权限',407:'网络代理要求身份验证'}.get(code,'远程服务返回错误')
        return f'HTTP {code} · {detail}'
    reason=getattr(exc,'reason',exc)
    if isinstance(reason,ssl.SSLError):return 'TLS 证书或握手失败，请检查系统时间和受信任证书'
    if isinstance(reason,socket.gaierror):return '域名解析失败，请检查网络与 DNS'
    if isinstance(reason,TimeoutError):return '请求超时，请检查当前网络或代理'
    if isinstance(reason,ConnectionRefusedError):return '连接被拒绝，请检查网络和代理服务'
    if isinstance(reason,ConnectionResetError):return '连接被重置，请检查网络稳定性'
    if isinstance(exc,URLError):return '网络连接失败，请检查网络或代理'
    if isinstance(exc,(ValueError,TypeError,KeyError,IndexError)):return '响应格式或工具调用不符合要求'
    return '请求未完成，请检查本机服务'

@router.post('/connection')
def connection(x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请使用本地页面')
    if offline:return {'message':'本地预览模式，仅支持离线检索。请双击 Start.cmd 使用正式服务。'}
    if not key():return {'message':'请运行 scripts/windows/ConfigureKey.cmd 保存密钥'}
    import urllib.request as http,json
    try:
        req=http.Request("https://api.deepseek.com/models",headers={"Authorization":"Bearer "+key()})
        with http.urlopen(req,timeout=10) as r:
            available=any(x["id"]=="deepseek-flash" for x in json.load(r)["data"])
        return {"ok":available,"message":"身份验证通过 · deepseek-flash 可用" if available else "认证成功，但未找到 deepseek-flash"}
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
    from rag_lab import retriever,rerank
    try:
        if strategy=='semantic':
            from semantic_lab.core import search as semantic_search
            try:hits=semantic_search(q[:500],kind)
            except (OSError,ImportError,RuntimeError) as exc:raise HTTPException(503,'本地语义模型或索引不可用，请检查模型安装并重建索引。') from exc
        elif strategy=='auto':
            from graph_lab.auto import search as auto_search
            hits=auto_search(q[:500],kind)
        elif strategy=='graph':
            from graph_lab.core import search as graph_search
            hits=graph_search(q[:500],kind)
        elif strategy in ('graph-local','graph-global'):
            from graph_lab.search_modes import search_local,search_global
            hits=(search_local if strategy=='graph-local' else search_global)(q[:500],kind)
        else:
            hits=rerank.search(q[:500],kind) if strategy=='fusion' else retriever.search(q[:500],kind,strategy)
    except ValueError as e:
        raise HTTPException(400,str(e)) from e
    for h in hits:
        h['text']=re.sub(r'[\x00-\x1f]+',' ',h['text']).strip()
    return hits

@router.post('/ask')
def ask(q:str=Form(),kind:str=Form('全部'),summary:str=Form(''),x_local:str=Header(''),strategy:str='active'):
    if x_local!='1':raise HTTPException(403,'请从本地页面提问')
    from answer_lab import generation as gen
    hits=search(q,kind,strategy)
    if not hits:return gen.public(gen.no_evidence(hits))
    if offline:raise HTTPException(503,"当前为离线预览。请双击 Start.cmd 打开正式平台。")
    api_key=key()
    if not api_key:raise HTTPException(400,'请在本机 .env 文件填写 DEEPSEEK_API_KEY，仍可使用本地检索。')
    try:return gen.public(gen.generate(q,hits,summary,api_key))
    except Exception as exc:raise HTTPException(502,"DeepSeek 未生成回答 · "+remote_error(exc))

@router.get('/graphrag/graph')
def evidence_graph(term:str='轴承',kind:str='全部',x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'仅允许本地平台访问。')
    if not term.strip() or len(term)>500 or kind not in ('全部','轴承','柴油机','通用'):
        raise HTTPException(400,'请输入有效术语及文献范围。')
    from graph_lab.core import engine
    return engine().explore(term,kind)

@router.get('/graphrag/communities')
def evidence_communities(kind:str='全部',x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'仅允许本地平台访问。')
    from graph_lab.community import SCOPES,report
    if kind not in SCOPES:raise HTTPException(400,'请选择有效文献范围。')
    return report(kind)

@router.get('/graphrag/evaluate')
def evidence_graph_eval(x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'仅允许本地平台访问。')
    from graph_lab.evaluate import evaluate
    try:return evaluate()
    except (ValueError,FileNotFoundError,KeyError) as e:raise HTTPException(400,str(e)[:300]) from e
