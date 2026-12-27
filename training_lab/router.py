from fastapi import APIRouter,Header,Form,HTTPException
from fastapi.responses import StreamingResponse
from workflow_lab.router import local
from . import core,store
router=APIRouter(prefix='/training-lab',tags=['Beginner model training'])

def fail(e):
    if isinstance(e,FileNotFoundError):return HTTPException(404,'训练记录或数据不存在。')
    if isinstance(e,(ValueError,TypeError,KeyError,IndexError)):return HTTPException(400,str(e)[:300])
    return HTTPException(500,'本地模型计算失败：'+type(e).__name__)

@router.get('/options')
def options(x_local:str=Header('')):
    local(x_local);return core.options()

@router.post('/train')
def train(kind:str=Form(...),algorithm:str=Form('rf'),hold:str=Form(...),window:int=Form(2048),trees:int=Form(120),c:float=Form(1),seed:int=Form(42),x_local:str=Header('')):
    local(x_local)
    if not store.BUSY.acquire(blocking=False):raise HTTPException(409,'当前已有模型训练或复核任务，请等待完成。')
    try:
        cfg=core.config(kind,algorithm,hold,window,trees,c,seed)
        r,model,pred=core.run(cfg)
        return store.save(r,model,pred)
    except Exception as e:raise fail(e) from e
    finally:store.BUSY.release()

@router.get('/history')
def history(x_local:str=Header('')):
    local(x_local)
    with store.LOCK:return {'runs':store.history(),'limit':store.MAX_RUNS}
@router.get('/run/{run_id}')
def detail(run_id:str,x_local:str=Header('')):
    local(x_local)
    try:return store.load(run_id)
    except Exception as e:raise fail(e) from e

@router.post('/run/{run_id}/recheck')
def recheck(run_id:str,x_local:str=Header('')):
    local(x_local)
    if not store.BUSY.acquire(blocking=False):raise HTTPException(409,'当前已有模型训练或复核任务，请等待完成。')
    try:return store.recheck(run_id)
    except Exception as e:raise fail(e) from e
    finally:store.BUSY.release()

@router.get('/run/{run_id}/export')
def export(run_id:str,x_local:str=Header('')):
    local(x_local)
    try:return StreamingResponse(store.export(run_id),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="FaultLab-training-{run_id}.zip"'})
    except Exception as e:raise fail(e) from e
