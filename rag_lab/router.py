from threading import Lock
from fastapi import APIRouter,HTTPException,Header,Form
from . import evaluate as ev,retriever as r
router=APIRouter(prefix='/rag-eval',tags=['RAG retrieval evaluation'])
BUSY=Lock()
def local(x):
    if x!='1':raise HTTPException(403,'仅允许本地平台操作。')
def fail(e):
    return HTTPException(404 if isinstance(e,FileNotFoundError) else 400,str(e)[:300])
@router.get('/status')
def status(x_local:str=Header('')):
    local(x_local);return ev.status()
@router.get('/history')
def history(x_local:str=Header('')):
    local(x_local);return {'runs':ev.history()}
@router.get('/run/{run_id}')
def detail(run_id:str,x_local:str=Header('')):
    local(x_local)
    try:return ev.load(run_id)
    except (OSError,ValueError,TypeError) as e:raise fail(e) from e
@router.post('/run')
def run(x_local:str=Header('')):
    local(x_local)
    if not BUSY.acquire(False):raise HTTPException(409,'已有检索评估运行中。')
    try:return ev.save(ev.evaluate())
    except (OSError,ValueError,TypeError,KeyError) as e:raise fail(e) from e
    finally:BUSY.release()
@router.post('/activate')
def activate(method:str=Form(...),run_id:str=Form(''),x_local:str=Header('')):
    local(x_local)
    try:return ev.set_active(method,run_id)
    except (OSError,ValueError,TypeError,KeyError) as e:raise fail(e) from e
@router.get('/compare')
def compare(q:str,kind:str='全部',x_local:str=Header('')):
    local(x_local)
    if not q.strip() or len(q)>500 or kind not in ('轴承','柴油机','全部','通用'):raise HTTPException(400,'请输入有效的查询及文献范围。')
    idx=r.kb.index
    return {'query':q,'kind':kind,'fusion':ev.rerank.search(q,kind,idx),'legacy':r.search(q,kind,'legacy',idx),'hybrid':r.search(q,kind,'hybrid',idx),'active':r.active(idx)}
