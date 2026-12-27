from fastapi import APIRouter,Form,Header,HTTPException
from . import core as c
router=APIRouter(prefix='/case-lab',tags=['Persistent Research Agent Cases'])
def local(x):
    if x!='1':raise HTTPException(403,'请从本地平台操作。')
def call(fn,*args):
    try:return fn(*args)
    except HTTPException:raise
    except (OSError,ValueError,KeyError,TypeError) as e:raise HTTPException(400,str(e)[:300]) from e
@router.get('/history')
def history(x_local:str=Header('')):
    local(x_local);return {'cases':c.list_cases(),'max_turns':c.MAX_TURNS}
@router.get('/case/{case_id}')
def detail(case_id:str,x_local:str=Header('')):
    local(x_local);return call(c.detail,case_id)
@router.post('/create')
def create(title:str=Form(...),source:str=Form(...),channel:str=Form(...),model_id:str=Form(''),x_local:str=Header('')):
    local(x_local);return call(c.create,title,source,channel,model_id)
@router.post('/adopt')
def adopt(run_id:str=Form(...),title:str=Form(''),x_local:str=Header('')):
    local(x_local);return call(c.adopt,run_id,title)
@router.post('/plan')
def plan(case_id:str=Form(...),question:str=Form(...),mode:str=Form('auto'),reuse:bool=Form(True),x_local:str=Header('')):
    local(x_local);return call(c.plan,case_id,question,mode,reuse)
@router.post('/execute')
def execute(case_id:str=Form(...),plan_id:str=Form(...),x_local:str=Header('')):
    local(x_local);return call(c.execute,case_id,plan_id)
