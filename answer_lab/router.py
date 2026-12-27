from fastapi import APIRouter,Header,Form,HTTPException
import json
import routes
from . import core as c,generation as g
router=APIRouter(prefix='/answer-eval',tags=['Answer quality evaluation'])
def local(v):
    if v!='1':raise HTTPException(403,'请从本地页面操作。')
def fail(e):return HTTPException(404 if isinstance(e,FileNotFoundError) else 400,str(e)[:300])
@router.get('/status')
def status(x_local:str=Header('')):
    local(x_local)
    return {'key_configured':bool(routes.key()),'offline':routes.offline,'model':g.MODEL,'prompt_version':g.PROMPT_VERSION,'max_tokens':g.MAX_TOKENS}
@router.get('/history')
def history(x_local:str=Header('')):
    local(x_local);return {'runs':c.history()}
@router.get('/run/{run_id}')
def detail(run_id:str,x_local:str=Header('')):
    local(x_local)
    try:return c.public(c.read(run_id))
    except (OSError,ValueError,KeyError,TypeError) as e:raise fail(e) from e
@router.post('/prepare')
def prepare(x_local:str=Header('')):
    local(x_local)
    try:return c.prepare()
    except (OSError,ValueError,KeyError,TypeError) as e:raise fail(e) from e
@router.post('/generate')
def generate(run_id:str=Form(...),case_id:str=Form(...),consent:str=Form(''),x_local:str=Header('')):
    local(x_local)
    try:return c.generate_one(run_id,case_id,consent)
    except (OSError,ValueError,KeyError,TypeError) as e:raise fail(e) from e
@router.post('/review')
def review(run_id:str=Form(...),case_id:str=Form(...),scores_json:str=Form(...),note:str=Form(...),x_local:str=Header('')):
    local(x_local)
    try:return c.review(run_id,case_id,json.loads(scores_json),note)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:raise fail(e) from e
