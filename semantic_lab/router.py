"""Local opt-in model/index status, rebuilding and retrieval evaluation tasks."""
from threading import Lock,Thread
from fastapi import APIRouter,HTTPException,Header
from . import core,evaluate
router=APIRouter(prefix='/semantic',tags=['Local semantic retrieval'])
LOCK=Lock()
JOB={'kind':None,'state':'idle','completed':0,'total':0,'message':''}
def local(v):
    if v!='1':raise HTTPException(403,'仅允许从本地平台操作。')
def job():
    with LOCK:return dict(JOB)
def progress(n,total):
    with LOCK:JOB.update(completed=n,total=total)
def launch(kind,fn):
    with LOCK:
        if JOB['state']=='running':raise HTTPException(409,'语义索引或评估任务正在运行。')
        JOB.update(kind=kind,state='running',completed=0,total=0,message='')
    def work():
        try:
            fn()
            with LOCK:JOB.update(state='done',message='已完成。')
        except Exception as e:
            # Do not return paths, model payloads or Python traceback to the browser.
            detail=str(e) if isinstance(e,ValueError) else type(e).__name__
            with LOCK:JOB.update(state='error',message=detail[:220])
    Thread(target=work,name='faultlab-semantic',daemon=True).start()
    return job()
@router.get('/status')
def status(x_local:str=Header('')):
    local(x_local)
    return {**core.status(),'job':job(),'evaluation':evaluate.latest()}
@router.post('/build')
def build(x_local:str=Header('')):
    local(x_local)
    if not core.status()['installed']:raise HTTPException(409,'请先运行 scripts/windows/SetupSemantic.cmd 安装模型。')
    return launch('build',lambda:core.build(progress=progress))
@router.post('/evaluate')
def run(x_local:str=Header('')):
    local(x_local)
    if not core.status()['ready']:raise HTTPException(409,'请先准备语义索引。')
    return launch('evaluate',lambda:evaluate.save(evaluate.evaluate(progress=progress)))
