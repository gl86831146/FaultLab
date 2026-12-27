"""Local-only maintenance API. Recovery remains an offline, explicit CLI operation."""
from contextlib import ExitStack,contextmanager
from threading import Lock
from fastapi import APIRouter,Header,HTTPException,Form
from fastapi.responses import FileResponse
from . import core
from workflow_lab import router as w
from case_lab import core as cases
from center_lab import core as center
from training_lab import store as training
from dataset_lab import store as dataset
from rag_lab import evaluate as rag
from answer_lab import core as answer
import knowledge as kb
from zipfile import BadZipFile

router=APIRouter(prefix='/maintenance',tags=['Local maintenance'])
LOCK=Lock()
def local(x):
    if x!='1':raise HTTPException(403,'请从本地平台访问')
def bad(e):
    if isinstance(e,FileNotFoundError):return HTTPException(404,'备份不存在')
    return HTTPException(400,str(e)[:250]) if isinstance(e,(ValueError,TypeError,KeyError,BadZipFile)) else HTTPException(500,'本地维护操作失败，请检查磁盘空间与文件权限')
@contextmanager
def snapshot():
    # Non-blocking acquisition avoids deadlocks with nested case/workflow calls.
    with ExitStack() as stack:
        for lock in (LOCK,cases.LOCK,w.LOCK,training.BUSY,training.LOCK,dataset.LOCK,center.LOCK,rag.LOCK,answer.LOCK,kb.LOCK):
            if not lock.acquire(blocking=False):raise HTTPException(409,'有本地任务或文献导入正在运行，请等待完成后重试')
            stack.callback(lock.release)
        if cases.ACTIVE or w.ACTIVE or answer.ACTIVE:raise HTTPException(409,'存在正在执行的实验，请等待完成后重试')
        yield
@router.get('/status')
def status(x_local:str=Header('')):
    local(x_local)
    try:
        backups,bad_count=core.list_backups(core.DIR)
        return {'backups':backups,'unreadable':bad_count,'limit':core.MAX_BACKUPS,'service':'online',
                'busy':bool(cases.ACTIVE or w.ACTIVE or answer.ACTIVE or training.BUSY.locked()),'created_at':core.now()}
    except (ValueError,TypeError,KeyError,OSError,BadZipFile) as e:raise bad(e)
@router.get('/audit')
def audit(x_local:str=Header('')):
    local(x_local)
    try:
        with snapshot():return core.audit(core.ROOT)
    except HTTPException:raise
    except (ValueError,TypeError,KeyError,OSError) as e:raise bad(e)
@router.post('/backup')
def backup(include_public:bool=Form(False),x_local:str=Header('')):
    local(x_local)
    try:
        with snapshot():return core.create(core.ROOT,core.DIR,include_public)
    except HTTPException:raise
    except (ValueError,TypeError,KeyError,OSError,BadZipFile) as e:raise bad(e)
@router.post('/backup/{backup_id}/verify')
def verify(backup_id:str,x_local:str=Header('')):
    local(x_local)
    try:
        p=core.backup_path(backup_id,core.DIR);m=core.verify(p)
        if m['id']!=backup_id:raise ValueError('备份 ID 不一致')
        return core.brief(m,p)|{'verified':True}
    except (ValueError,TypeError,KeyError,OSError,BadZipFile) as e:raise bad(e)
@router.get('/backup/{backup_id}/download')
def download(backup_id:str,x_local:str=Header('')):
    local(x_local)
    try:
        p=core.backup_path(backup_id,core.DIR);m=core.verify(p)
        if m['id']!=backup_id:raise ValueError('备份 ID 不一致')
        return FileResponse(p,media_type='application/zip',filename='FaultLab-backup-'+backup_id+'.zip')
    except (ValueError,TypeError,KeyError,OSError,BadZipFile) as e:raise bad(e)

