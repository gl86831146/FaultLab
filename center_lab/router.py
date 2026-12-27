from fastapi import APIRouter,Header,Form,HTTPException
from fastapi.responses import StreamingResponse
import json
from . import core as c,compare as co
router=APIRouter(prefix='/research-center',tags=['Research experiment management'])
def local(v):
    if v!='1':raise HTTPException(403,'请从本地平台操作。')
def call(fn,*args):
    try:return fn(*args)
    except HTTPException:raise
    except FileNotFoundError as e:raise HTTPException(404,'归档记录不存在。') from e
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:raise HTTPException(400,str(e)[:300]) from e
@router.get('/inventory')
def inventory(x_local:str=Header('')):
    local(x_local);return call(c.inventory)
@router.get('/record/{kind}/{id}')
def record(kind:str,id:str,x_local:str=Header('')):
    local(x_local);return call(c.details,kind,id)
@router.get('/projects')
def projects(x_local:str=Header('')):
    local(x_local);return {'projects':call(c.projects)}
@router.post('/project')
def create(title:str=Form(...),question:str=Form(''),note:str=Form(''),status:str=Form('active'),x_local:str=Header('')):
    local(x_local);return call(c.create,title,question,note,status)
@router.get('/project/{id}')
def detail(id:str,x_local:str=Header('')):
    local(x_local);return call(c.project_detail,id)
@router.post('/project/{id}/edit')
def edit(id:str,revision:int=Form(...),title:str=Form(...),question:str=Form(''),note:str=Form(''),status:str=Form('active'),x_local:str=Header('')):
    local(x_local);return call(c.edit,id,revision,title,question,note,status)
@router.post('/project/{id}/members')
def members(id:str,revision:int=Form(...),items_json:str=Form(...),x_local:str=Header('')):
    local(x_local)
    if len(items_json)>20000:raise HTTPException(400,'引用清单过长。')
    return call(lambda:c.members(id,revision,json.loads(items_json)))
@router.get('/project/{id}/export')
def export(id:str,x_local:str=Header('')):
    local(x_local);return StreamingResponse(call(c.export,id),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="FaultLab-Project-{id}.zip"'})
@router.get('/compare')
def compare(ids:str,x_local:str=Header('')):
    local(x_local);return call(co.compare,ids.split(','))
