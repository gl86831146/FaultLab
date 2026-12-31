"""Adaptive execution using the original workflow archive and existing real tools."""
import json,time
from typing import Annotated
from pathlib import Path
from fastapi import Request,APIRouter,Form,Header,HTTPException
from workflow_lab import router as w
from . import experience,policy,remote,function_calls as fc
from report_lab.evidence import source_match

router=APIRouter(prefix='/adaptive',tags=['Adaptive research Agent'])

def record(run_id):
    r=w.load(run_id)
    if not isinstance(r,dict) or r.get('id')!=run_id:raise HTTPException(409,'任务档案编号不匹配。')
    if 'adaptive' not in r:raise HTTPException(404,'Not an adaptive run.')
    a=r['adaptive']
    if a['status']=='running' and run_id not in w.ACTIVE:
        for s in r['steps']+a['extras']:
            if s['state']=='running':s.update(state='interrupted',error='服务中断，未取得完成证据。')
        a['status']='interrupted';a['interrupt_reason']='service_restart'
    return r

@router.get('/capabilities')
def capabilities(request:Request,x_local:str=Header('')):
    w.local(x_local)
    return {'version':'2.0','preview':request.app.title=='FaultLab local preview','deepseek_ready':bool(remote.existing.key()) and not remote.existing.offline}

@router.get('/history')
def history(x_local:str=Header('')):
    w.local(x_local)
    with w.LOCK:
        items=[]
        for r,row in experience.recent():
            if row is None or not isinstance(r.get('question'),str):continue
            items.append(dict(id=row['id'],created=row['created'],question=r['question'],
                              source=r['source'],status=row['status']))
            if len(items)>=30:break
        return {'runs':items}

@router.get('/run/{run_id}')
def detail(run_id:str,x_local:str=Header('')):
    w.local(x_local)
    with w.LOCK:return forecast(record(run_id))

@router.get('/experience')
def experience_list(source:str,channel:str,goal:str,x_local:str=Header('')):
    w.local(x_local)
    with w.LOCK:return {'items':experience.matches(source,channel,goal)}

@router.get('/evaluation')
def evaluation(kind:str='all',mode:str='all',x_local:str=Header('')):
    w.local(x_local)
    with w.LOCK:result=experience.metrics(kind,mode)
    try:
        path=Path(__file__).with_name('last_check.json')
        if not path.is_symlink() and path.stat().st_size<150000:
            check=json.loads(path.read_text('utf8'))
            if (isinstance(check,dict) and check.get('version')=='2.0'
                and isinstance(check.get('rows'),list) and len(check['rows'])==check.get('total')==12
                and all(isinstance(row,dict) and type(row.get('passed')) is bool for row in check['rows'])
                and sum(row['passed'] for row in check['rows'])==check.get('passed')):
                result['benchmark']=check
    except (OSError,ValueError):pass
    return result

@router.post('/start')
def start(question:str=Form(...),source:str=Form(...),channel:str=Form(...),goal:str=Form('diagnosis'),model_id:str=Form(''),vmd:bool=Form(False),remote_enabled:bool=Form(False),consent:str=Form(''),x_local:str=Header(''),tool_mode:bool=Form(False),memory_id:str=Form(''),memory_digest:str=Form('')):
    w.local(x_local)
    if goal not in policy.ALLOWED:raise HTTPException(400,'请选择支持的任务范围。')
    if tool_mode:
        if not remote_enabled or consent!='tools-v1':raise HTTPException(400,'请明确授权多轮工具调用。')
        if goal!='diagnosis':raise HTTPException(400,'多轮模式仅适用于综合诊断。')
        if remote.existing.offline or not remote.existing.key():raise HTTPException(400,'DeepSeek 不可用，请选择本地模式。')
    elif remote_enabled and consent!='1':raise HTTPException(400,'调用 DeepSeek 需要明确授权。')
    allowed=policy.ALLOWED[goal]
    if model_id and 'model' not in allowed:raise HTTPException(400,'当前范围不调用模型。')
    # Reuse the original manifest, data/source validation and model compatibility checks.
    with w.LOCK:
        if memory_id and remote_enabled:raise HTTPException(400,'复用历史步骤时请选择本地模式。')
        memory=experience.select(memory_id,source,channel,goal,memory_digest) if memory_id else None
        r=w.start(question=question,source=source,channel=channel,tools_json=json.dumps(allowed),vmd=vmd,planner='manual',plan_id='',x_local='1',model_id=model_id)
        if 'refs' in allowed:
            from graph_lab import auto
            r['manifest']['retrieval']['method']=auto.VERSION
            r['manifest']['code'].update({name:w.hashfile(w.ROOT/name) for name in auto.FILES})
        r['steps']=[]
        r['planner']={'type':'adaptive-deepseek' if remote_enabled else 'adaptive-local','model':w.MODEL if remote_enabled else None,'plan_id':None}
        r['manifest']['code'].update({f'adaptive_lab/{n}':w.hashfile(w.ROOT/'adaptive_lab'/n) for n in ('router.py','policy.py','remote.py','function_calls.py','experience.py')})
        r['adaptive']={'version':policy.VERSION,'goal':goal,'allowed':allowed,'max_actions':policy.BUDGET,'status':'ready','remote_enabled':remote_enabled,'remote_attempts':0,'decisions':[],'extras':[],'final':None}
        if memory:r['adaptive']['memory']=memory
        if tool_mode:
            r['planner']['type']='adaptive-tools'
            r['adaptive'].update(tool_mode=True,remote_limit=fc.BUDGET,version='evidence-loop-v2.0-tools')
        w.save(r)
        return forecast(r)

def build_params(r,action):
    if action in ('signal','model'):return w.params_for(r,action)
    if action=='refs':
        p=w.params_for(r,action)
        p['intent']=r['question'][:500]
        return p
    if action=='signal_check':
        s=next(s for s in r['steps'] if s['tool']=='signal')['output']
        p=w.params_for(r,'signal')
        p.update(start=s['count'],count=min(4096,s['total']-s['count']),window=512,vmd=False)
        return p
    if action=='refs_retry':
        p=w.params_for(r,'refs')
        p['retry']=True
        p['q']='轴承 滚动轴承 振动 包络谱 特征频率 内圈 外圈 bearing envelope spectrum' if r['source']['kind']=='bearing' else '柴油机 微弱故障 多变量 状态监测 异常检测 diesel engine condition monitoring'
        return p
    raise ValueError('Unknown action')

def code_current(r):
    try:
        files=r['manifest']['code']
        for name,h in files.items():
            p=(w.ROOT/name).resolve()
            if Path(name).is_absolute() or not p.is_relative_to(w.ROOT.resolve()) or p.suffix not in ('.py','.js') or 'private' in Path(name).parts or not p.is_file() or w.hashfile(p)!=h:
                return False
        return True
    except (OSError,ValueError,KeyError,TypeError):return False

def forecast(r):
    a=r['adaptive']
    opts=policy.choices(r,policy.inspect(r,w.digest)) if a['status']=='ready' and len(a['decisions'])<a['max_actions'] else []
    a['forecast']={'options':[{'action':k,'reason':v} for k,v in opts],
                   'remaining':max(0,a['max_actions']-len(a['decisions'])),
                   'recoverable':a['status']=='interrupted' and a.get('interrupt_reason')=='service_restart' and not a.get('recovery')}
    return r

@router.post('/recover')
def recover(run_id:str=Form(...),x_local:str=Header('')):
    w.local(x_local)
    with w.LOCK:
        if run_id in w.ACTIVE:raise HTTPException(409,'动作仍在运行。')
        r=record(run_id);a=r['adaptive']
        if a['status']!='interrupted' or a.get('interrupt_reason')!='service_restart' or a.get('recovery'):
            raise HTTPException(409,'此任务不能安全恢复，请创建新任务。')
        if not source_match(r) or not code_current(r):
            raise HTTPException(409,'数据或代码已变化，请创建新任务。')
        if any(s['state']=='done' and not policy.verified(s,w.digest) for s in r['steps']+a['extras']):
            raise HTTPException(409,'已有证据校验失败，不能恢复。')
        info=r['manifest'].get('retrieval')
        if info and info['library_sha256']!=w.rag_retriever.engine(w.rag_retriever.kb.index).fingerprint:
            raise HTTPException(409,'检索语料已变化，请创建新任务。')
        a['recovery']={'time':w.now(),'mode':'local-only','preserved':[s['evidence_id'] for s in r['steps']+a['extras'] if policy.verified(s,w.digest)],
                       'interrupted':[s['evidence_id'] for s in r['steps']+a['extras'] if s['state']=='interrupted']}
        a['remote_stop']='服务中断后仅本地恢复，不重复远程请求。'
        a['status']='ready';a['final']=None
        w.save(r)
        return forecast(r)

@router.post('/advance')
def advance(run_id:str=Form(...),x_local:str=Header(''),local_only:bool=Form(False),expected_step:Annotated[int,Form()]=-1):
    w.local(x_local)
    with w.LOCK:
        r=record(run_id);a=r['adaptive']
        if run_id in w.ACTIVE:raise HTTPException(409,'智能体正在执行当前动作。')
        if a['status']!='ready':return forecast(r)
        if expected_step!=-1 and expected_step!=len(a['decisions']):
            raise HTTPException(409,'任务进度已变化，已阻止重复请求。请重新查看当前任务。')
        if any(s['state']=='done' and not policy.verified(s,w.digest) for s in r['steps']+a['extras']):
            a.update(status='interrupted',final=dict(status='interrupted',message='已保存证据校验失败，停止执行。',issues=['请核对实验档案'],limitations=[]))
            w.save(r);return forecast(r)
        if not source_match(r) or not code_current(r):
            a['status']='interrupted';a['final']={'status':'interrupted','message':'原始数据或工具代码与本次实验清单不一致，请重新创建任务。','issues':['执行环境已变化'],'limitations':[]}
            w.save(r);return forecast(r)
        o=policy.inspect(r,w.digest);options=policy.choices(r,o)
        if not options or len(a['decisions'])>=a['max_actions']:
            a['final']=policy.conclusion(r,o);a['status']=a['final']['status'];w.save(r);return forecast(r)
        # Reserve before any slow operation; no duplicate concurrent execution.
        a['status']='running';w.ACTIVE.add(run_id)
        multi=a.get('tool_mode',False)
        if local_only and a['remote_enabled']:a['remote_stop']='已选择仅本地继续'
        limit=fc.BUDGET if multi else 1
        use_remote=(a['remote_enabled'] and not a.get('remote_stop') and len(options)>1
                    and a['remote_attempts']<limit and (multi or bool(a['decisions'])))
        if use_remote:a['remote_attempts']+=1
        try:w.save(r)
        except BaseException:
            w.ACTIVE.discard(run_id)
            raise
    call_id=None
    action,reason=options[0];decision_source='local-policy';remote_note=None
    try:
        if use_remote:
            try:
                if multi:
                    action,call_id=fc.choose(r,options)
                    decision_source='deepseek-tools'
                else:
                    action=remote.choose(r['question'],r['source']['kind'],options,o)
                    decision_source='deepseek'
                reason=dict(options)[action]
            except Exception as e:
                action,reason=options[0]
                decision_source='local-policy';call_id=None
                from routes import remote_error
                remote_note='DeepSeek 未完成决策，后续仅本地执行。'+remote_error(e)
                a['remote_stop']=remote_note
        tool=fc.REGISTRY[action][0]
        extra=action not in a['allowed']
        p=build_params(r,action)
        eid=('A'+str(len(a['extras'])+1)) if extra else ('E'+str(len(r['steps'])+1))
        decision={'number':len(a['decisions'])+1,'action':action,'evidence_id':eid,'reason':reason,'source':decision_source,'observations':o,
                  'candidates':[k for k,_ in options],'time':w.now(),'remote_note':remote_note}
        if call_id:decision['call_id']=call_id
        if use_remote:decision['request_number']=a['remote_attempts']
        s={'evidence_id':eid,'tool':tool,'state':'running','started':w.now(),'input':p}
        if extra:s['action']=action
        a['decisions'].append(decision)
        (a['extras'] if extra else r['steps']).append(s)
        with w.LOCK:w.save(r)
        clock=time.perf_counter()
        try:
            obj=w.call_tool(tool,p);out=w.compact(tool,obj)
            s.update(state='done',output=out,result_sha256=w.digest(obj),summary_sha256=w.digest(out))
        except HTTPException as e:s.update(state='error',error=str(e.detail)[:300],http_status=e.status_code)
        except Exception as e:s.update(state='error',error='Local tool failed: '+type(e).__name__)
        s.update(finished=w.now(),seconds=round(time.perf_counter()-clock,3))
        o2=policy.inspect(r,w.digest)
        decision['review']=o2
        decision['tool_state']=s['state']
        remaining=policy.choices(r,o2)
        if not remaining or len(a['decisions'])>=a['max_actions']:
            a['final']=policy.conclusion(r,o2);a['status']=a['final']['status']
        else:a['status']='ready'
        with w.LOCK:w.save(r)
        return forecast(r)
    except BaseException:
        with w.LOCK:
            a['status']='interrupted';a['interrupt_reason']='execution_error'
            for entry in r['steps']+a['extras']:
                if entry['state']=='running':entry.update(state='interrupted',error='动作中断，未取得证据。')
            w.save(r)
        raise
    finally:
        with w.LOCK:w.ACTIVE.discard(run_id)
