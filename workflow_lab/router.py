"""Persistent, server-generated research workflow evidence (public records only)."""
from pathlib import Path
from typing import Annotated
from datetime import datetime,timezone
from hashlib import sha256
from threading import RLock
from uuid import uuid4,UUID
import json,platform,time,os
import numpy,scipy,sklearn
from fastapi import APIRouter,HTTPException,Form,Header
from routes import search,key,offline
from signal_lab import router as signal_tool
from agent_lab import router as model_tool
from .remote import remote_plan,parse_plan,MODEL,ORDER
from training_lab import inference as saved_inference
from rag_lab import retriever as rag_retriever

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'private/workflow_runs'
router=APIRouter(prefix='/workflow',tags=['Research Agent'])
LOCK=RLock()
ACTIVE=set()
PLANS={}
MAX_RUNS=1000

def local(v):
    if v!='1':raise HTTPException(403,'Use the local FaultLab page.')
def now():return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')
def canonical(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')
def digest(obj):return sha256(canonical(obj)).hexdigest()
def hashfile(p):
    h=sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def path_for(run_id):
    try:
        if str(UUID(run_id))!=run_id:raise ValueError
    except (ValueError,AttributeError):raise HTTPException(400,'Invalid run ID.')
    return DIR/(run_id+'.json')
def load(run_id):
    p=path_for(run_id)
    if not p.is_file():raise HTTPException(404,'Workflow record not found.')
    return json.loads(p.read_text('utf8'))
def save(r):
    DIR.mkdir(parents=True,exist_ok=True)
    p=path_for(r['id']);tmp=p.with_suffix('.tmp')
    tmp.write_bytes(canonical(r));os.replace(tmp,p)
def source_info(sid):
    item=next((x for x in signal_tool.catalog()['sources'] if x['id']==sid),None)
    if item is None:raise HTTPException(400,'Public record not found.')
    return item
def manifest(source):
    sid=source['id']
    if source['kind']=='bearing':
        p=signal_tool.bearing_path(int(sid.split('-')[1]))
        data={'path':p.relative_to(ROOT).as_posix(),'sha256':hashfile(p),'normal_resample':int(sid.split('-')[1])<105}
    else:
        p=ROOT/'diesel_lab/marine.zip'
        member=signal_tool.marine_files()[int(sid.split('-')[1])][0]
        data={'path':p.relative_to(ROOT).as_posix(),'sha256':hashfile(p),'zip_member':member}
    paths=['workflow_lab/router.py','workflow_lab/remote.py','workflow_lab/planner.js','signal_lab/router.py','signal_lab/core.py','agent_lab/models.py','agent_lab/router.py','agent_lab/public_data.py','experiment_v2.py','diesel_lab/train.py','knowledge.py','routes.py']
    return {'source':data,'code':{n:hashfile(ROOT/n) for n in paths},'training_manifest':hashfile(ROOT/'four/hashes.json') if source['kind']=='bearing' else data['sha256'],
        'library_docs':{p.name:hashfile(p) for p in sorted((ROOT/'private').glob('doc*.json'))},
        'versions':{'python':platform.python_version(),'numpy':numpy.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__}}
def params_for(r,k):
    if k=='signal':return {'source':r['source']['id'],'channel':r['channel']['id'],'start':0,'count':4096,'window':512,'vmd':r['vmd'],'k':3,'alpha':2000,'lo':0,'hi':0}
    if k=='model':
        saved=r['manifest'].get('saved_model')
        return {'demo':r['source']['id'],'split':'hold-out complete load/experiment',**({'saved_model':saved} if saved else {})}
    device='bearing'==r['source']['kind']
    kind='\u8f74\u627f' if device else '\u67f4\u6cb9\u673a'
    m=next((s.get('output') for s in r['steps'] if s['tool']=='model' and s['state']=='done'),None)
    context=m.get('title','') if m else ''
    terms='\u632f\u52a8 \u5305\u7edc\u8c31 \u6545\u969c\u8bca\u65ad' if device else '\u591a\u5143\u7edf\u8ba1 \u5fae\u5f31\u6545\u969c \u68c0\u6d4b'
    return {'q':' '.join([kind,r['question'][:320],context,terms])[:480],'kind':kind,**({'retrieval':r['manifest']['retrieval']} if 'retrieval' in r['manifest'] else {})}
def call_tool(k,p):
    if k=='signal':return signal_tool.analyze(**p,fs=0,file=None,x_local='1')
    if k=='model':
        if p.get('saved_model'):
            try:return saved_inference.predict(p['saved_model'])
            except (ValueError,KeyError,TypeError,OSError) as e:raise HTTPException(400,str(e)[:300]) from e
        return model_tool.run(file=None,kind='auto',demo=p['demo'],channel='',fs=0,x_local='1')
    info=p.get('retrieval')
    if info:
        idx=rag_retriever.kb.index
        if info['library_sha256']!=rag_retriever.engine(idx).fingerprint or info['code_sha256']!=hashfile(ROOT/'rag_lab/retriever.py'):
            raise HTTPException(409,'本次工作流的检索语料或算法已变化，请重新创建任务。')
        from routes import re
        if info['method']=='intent-router-v1':
            from graph_lab import auto
            hits,decision=auto.run(p['q'],p['kind'],idx,intent=p.get('intent'),retry=p.get('retry',False))
            info=dict(info,route=decision)
        else:
            hits=rag_retriever.search(p['q'],p['kind'],info['method'],idx)
        for h in hits:h['text']=re.sub(r'[\x00-\x1f]+',' ',h['text']).strip()
        return {'query':p['q'],'hits':hits,'retrieval':info}
    return {'query':p['q'],'hits':search(p['q'],p['kind'],'legacy')}
def compact(k,obj):
    if k=='signal':
        # Persist the measured statistics and peak lists, not every plotted sample.
        keep=('meta','total','start','count','fs','timed','stats','interval','resolution','band')
        out={n:obj[n] for n in keep if n in obj}
        for n in ('fft','envelope'):
            if n in obj:out[n]={'peaks':obj[n]['peaks']}
        if obj.get('stft'):out['stft']={n:obj['stft'][n] for n in ('step','window','peak')}
        if obj.get('vmd'):out['vmd']={n:obj['vmd'][n] for n in ('centers','residual_rms','converged','iterations','k','alpha','count')}
        return out
    # Model outputs and retrieval snippets are already summaries.
    return obj
def visible_record(r):
    # A run aborted by service shutdown is visible as interrupted; do not pretend it completed.
    if r['id'] not in ACTIVE:
        for s in r['steps']:
            if s['state']=='running':s['state']='interrupted';s['error']='Service was interrupted before a result was recorded.'
    return r
@router.get('/capabilities')
def capabilities():
    return {'schema':1,'deepseek_ready':bool(key()) and not offline,'model':MODEL,'archive':True,'public_only':True,'saved_models':True}

@router.get('/models')
def models(source:str,x_local:str=Header('')):
    local(x_local);source_info(source)
    return {'models':saved_inference.compatible(source)}

@router.post('/plan')
def plan(question:str=Form(...),kind:str=Form(...),consent:str=Form(''),x_local:str=Header('')):
    local(x_local)
    question=question.strip()
    if not 1<=len(question)<=500 or kind not in ('bearing','diesel'):raise HTTPException(400,'Invalid task or device.')
    if consent!='1':raise HTTPException(400,'Explicit consent is required for the DeepSeek planning request.')
    p=remote_plan(question,kind);token=str(uuid4())
    with LOCK:
        # Limit in-memory receipts to one hour and 128 entries.
        for k,v in list(PLANS.items()):
            if time.monotonic()-v['created']>3600:PLANS.pop(k,None)
        while len(PLANS)>=128:PLANS.pop(next(iter(PLANS)))
        PLANS[token]={'question':question,'kind':kind,'plan':p,'created':time.monotonic()}
    return {**p,'plan_id':token,'planner':'deepseek','model':MODEL}

@router.post('/start')
def start(question:str=Form(...),source:str=Form(...),channel:str=Form(''),tools_json:str=Form(...),vmd:bool=Form(False),planner:str=Form('local'),plan_id:str=Form(''),x_local:str=Header(''),model_id:Annotated[str,Form()]=''):
    local(x_local)
    question=question.strip()
    if not 1<=len(question)<=500 or len(tools_json)>100 or planner not in ('local','manual','deepseek'):raise HTTPException(400,'Invalid task parameters.')
    src=source_info(source)
    try:
        p=parse_plan(json.dumps({'tools':json.loads(tools_json),'vmd':vmd}),src['kind'])
    except (ValueError,TypeError):raise HTTPException(400,'The plan contains invalid tools.')
    if vmd!=p['vmd']:raise HTTPException(400,'VMD is not applicable to this source or plan.')
    ch=next((c for c in src['channels'] if c['id']==channel),None)
    if 'signal' in p['tools'] and ch is None:raise HTTPException(400,'Invalid signal channel.')
    saved=None
    if model_id:
        if 'model' not in p['tools']:raise HTTPException(400,'所选计划不包含模型工具。')
        try:saved=saved_inference.prepare(model_id,source)
        except (ValueError,KeyError,TypeError,OSError) as e:raise HTTPException(400,str(e)[:300]) from e
    with LOCK:
        if planner=='deepseek':
            receipt=PLANS.get(plan_id)
            if receipt is None or time.monotonic()-receipt['created']>3600 or receipt['question']!=question or receipt['kind']!=src['kind'] or receipt['plan']!=p:
                raise HTTPException(400,'DeepSeek plan receipt is invalid or expired; regenerate the plan.')
        DIR.mkdir(parents=True,exist_ok=True)
        if sum(1 for _ in DIR.glob('*.json'))>=MAX_RUNS:raise HTTPException(409,'Local archive reached its 1000-run limit. Export existing records before managing the archive.')
        r={'schema':1,'id':str(uuid4()),'created':now(),'question':question,'source':{k:src[k] for k in ('id','label','kind')},'channel':ch,
           'vmd':p['vmd'],'planner':{'type':planner,'model':MODEL if planner=='deepseek' else None,'plan_id':plan_id if planner=='deepseek' else None},
           'manifest':manifest(src),'steps':[{'evidence_id':f'E{i+1}','tool':k,'state':'waiting'} for i,k in enumerate(p['tools'])]}
        if 'refs' in p['tools']:
            idx=rag_retriever.kb.index
            chash=hashfile(ROOT/'rag_lab/retriever.py')
            r['manifest']['retrieval']={'method':rag_retriever.active(idx),'library_sha256':rag_retriever.engine(idx).fingerprint,'code_sha256':chash}
            r['manifest']['code']['rag_lab/retriever.py']=chash
        if saved:
            r['manifest']['saved_model']=saved
            r['manifest']['code']['training_lab/inference.py']=hashfile(ROOT/'training_lab/inference.py')
            r['manifest']['code']['training_lab/store.py']=hashfile(ROOT/'training_lab/store.py')
            r['manifest']['code']['training_lab/core.py']=hashfile(ROOT/'training_lab/core.py')
        save(r)
    return r

@router.post('/step')
def step(run_id:str=Form(...),tool:str=Form(...),x_local:str=Header('')):
    local(x_local)
    with LOCK:
        r=load(run_id)
        if r.get("adaptive"):raise HTTPException(409,"Use adaptive advance for this run.")
        if run_id in ACTIVE:raise HTTPException(409,'This workflow is already executing.')
        s=next((x for x in r['steps'] if x['state'] in ('waiting','running')),None)
        if s is None or s['tool']!=tool or s['state']!='waiting':raise HTTPException(409,'Tool is not the next pending step, or the prior run was interrupted. Start a new workflow.')
        p=params_for(r,tool);s.update(state='running',started=now(),input=p)
        save(r);ACTIVE.add(run_id)
    clock=time.perf_counter()
    try:
        try:
            obj=call_tool(tool,p)
            out=compact(tool,obj)
            s.update(state='done',output=out,result_sha256=digest(obj),summary_sha256=digest(out))
        except HTTPException as e:
            s.update(state='error',error=str(e.detail)[:300])
        except Exception as e:
            s.update(state='error',error='Local tool failed: '+type(e).__name__)
        s.update(finished=now(),seconds=round(time.perf_counter()-clock,3))
        with LOCK:save(r)
        return s
    finally:
        with LOCK:ACTIVE.discard(run_id)

@router.get('/history')
def history(x_local:str=Header('')):
    local(x_local)
    with LOCK:
        out=[]
        if DIR.exists():
            for p in sorted(DIR.glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True)[:50]:
                try:r=visible_record(json.loads(p.read_text('utf8')))
                except (OSError,ValueError,KeyError):continue
                out.append({'id':r['id'],'created':r['created'],'question':r['question'],'source':r['source'],'planner':r['planner'],'states':[s['state'] for s in r['steps']]})
        return {'runs':out,'limit':MAX_RUNS}
@router.get('/history/{run_id}')
def detail(run_id:str,x_local:str=Header('')):
    local(x_local)
    with LOCK:return visible_record(load(run_id))
