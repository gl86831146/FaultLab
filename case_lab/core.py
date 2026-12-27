"""Persistent multi-turn research cases using existing verified workflow archives."""
from pathlib import Path
from uuid import UUID,uuid4
from threading import RLock
import json,os,re
from fastapi import HTTPException
from workflow_lab import router as w
from report_lab.evidence import source_match,verified_step
from .planner import choose,ORDER,NAMES,VERSION
DIR=w.ROOT/'private/research_cases'
LOCK=RLock()
ACTIVE=set()
MAX_CASES=100
MAX_TURNS=50
def fail(msg,code=400):raise HTTPException(code,msg)
def path(cid):
    try:
        if str(UUID(cid))!=cid:raise ValueError()
    except (ValueError,AttributeError,TypeError):fail('无效会话编号。')
    return DIR/(cid+'.json')
def load(cid):
    p=path(cid)
    if not p.is_file():fail('科研会话不存在。',404)
    return json.loads(p.read_text('utf8'))
def save(c):
    DIR.mkdir(parents=True,exist_ok=True);p=path(c['id']);tmp=p.with_suffix('.tmp')
    c['updated']=w.now();tmp.write_bytes(w.canonical(c));os.replace(tmp,p)
def act(turn):
    return {'id':turn['id'],'number':turn['number'],'question':turn['question'],'created':turn['created'],'state':turn['state'],'run_id':turn.get('run_id')}
def record(run_id):
    with w.LOCK:return w.visible_record(w.load(run_id))
def case_source(c):
    return {'source':c['source'],'manifest':{'source':c['source_manifest']}}
def require_source(c):
    if not source_match(case_source(c)):fail('当前公开原始数据已变化。请新建会话，不复用旧数据的证据。',409)
def source_equal(c,r):
    return r['source']['id']==c['source']['id'] and r['source']['kind']==c['source']['kind'] and r['manifest']['source']==c['source_manifest']
def model_equal(c,r):
    saved=r['manifest'].get('saved_model')
    wanted=c['model']
    if wanted is None:return saved is None
    return bool(saved and saved['id']==wanted['id'] and saved['model_sha256']==wanted['model_sha256'] and saved.get('predictions_sha256')==wanted.get('predictions_sha256'))
def step_matches(c,r,tool):
    if not source_equal(c,r):return False
    if tool=='signal':
        s=next((s for s in r['steps'] if s['tool']=='signal'),None);p=s.get('input',{}) if s else {}
        return bool(r.get('channel') and r['channel']['id']==c['channel']['id'] and p.get('channel')==c['channel']['id'] and p.get('source')==c['source']['id'])
    if tool=='model':return model_equal(c,r)
    return True
def make_ref(r,s):
    return {'run_id':r['id'],'evidence_id':s['evidence_id'],'tool':s['tool'],'summary_sha256':s['summary_sha256'],'result_sha256':s['result_sha256']}
def verify(c,ref):
    try:
        r=record(ref['run_id']);s,state=verified_step(r,ref['tool'])
        if state!='verified' or not step_matches(c,r,ref['tool']) or s['evidence_id']!=ref['evidence_id'] or s['summary_sha256']!=ref['summary_sha256'] or s.get('result_sha256')!=ref['result_sha256']:
            return None,'mismatch'
        return (r,s),'verified'
    except (HTTPException,OSError,ValueError,KeyError,TypeError):return None,'unavailable'
def find_latest(c):
    found={}
    # References are checked anew, never trusted just because a prior turn was successful.
    for t in reversed(c['turns']):
        for s in reversed(t['steps']):
            k=s['tool'];ref=s.get('ref')
            if k in found or not ref:continue
            v,state=verify(c,ref)
            if v:found[k]={'ref':ref,'turn':t['number'],'vmd':bool(v[0].get('vmd')),'created':v[0]['created']}
        if len(found)==3:break
    return found
def reconcile(c):
    # Recover completed steps from the real workflow archive if the service or tab was interrupted.
    if c['id'] in ACTIVE:return
    changed=False
    for t in c['turns']:
        if t['state']!='running':continue
        r=None
        if t.get('run_id'):
            try:r=record(t['run_id'])
            except HTTPException:pass
        for step in t['steps']:
            if step['action']!='run' or step.get('ref'):continue
            s=next((s for s in r['steps'] if s['tool']==step['tool']),None) if r else None
            if s and s['state']=='done' and step_matches(c,r,step['tool']) and verified_step(r,step['tool'])[1]=='verified':
                step.update(state='done',ref=make_ref(r,s))
            else:step.update(state='interrupted',error='服务中断；未取得可核验结果，不自动重跑。')
        t['state']='completed' if all(s['state'] in ('done','reused') for s in t['steps']) else 'interrupted';t['finished']=w.now();changed=True
    if changed:save(c)
def checked(cid):
    c=load(cid);reconcile(c);return c
def describe(c,ref):
    v,state=verify(c,ref)
    if not v:return {'ref':ref,'verification':state}
    r,s=v;o=s['output'];k=s['tool']
    if k=='signal':
        desc={'channel':o['meta']['channel'],'unit':o['meta']['unit'],'count':o['count'],'fs':o['fs'],'timed':o['timed'],'stats':o['stats'],'interval':o.get('interval'),'peaks':o.get('envelope',{}).get('peaks',[]),'vmd':o.get('vmd'),'note':o['meta'].get('note')}
    elif k=='model':
        desc={v:o.get(v) for v in ('title','method','split','stats','heads','rows','note','detail','model_artifact','comparison')}
    else:desc={'query':o['query'],'hits':o['hits'],'retrieval':o.get('retrieval')}
    return {'ref':ref,'verification':'verified','original_created':r['created'],'original_question':r['question'],'output':desc,'input':s.get('input')}
def view(c):
    # Expand evidence on read, not duplicate it in the case file.
    turns=[]
    for t in c['turns']:
        steps=[]
        for s in t['steps']:
            v=dict(s)
            if s.get('ref'):v['evidence']=describe(c,s['ref'])
            steps.append(v)
        turns.append({**t,'steps':steps})
    latest=find_latest(c)
    return {**c,'turns':turns,'memory':{k:{**v,'evidence':describe(c,v['ref'])} for k,v in latest.items()},
            'source_current':source_match(case_source(c)),'running':c['id'] in ACTIVE}
def detail(cid):
    with LOCK:return view(checked(cid))
def list_cases():
    with LOCK:
        if not DIR.exists():return []
        out=[]
        for p in sorted(DIR.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                c=checked(p.stem)
                out.append({k:c[k] for k in ('id','title','created','updated','source','channel','model')}|{'turn_count':len(c['turns']),'last_turn':act(c['turns'][-1]) if c['turns'] else None,'draft':bool(c['draft'])})
            except (OSError,ValueError,HTTPException,KeyError,TypeError):continue
        return out
def create(title,source,channel,model_id='',adopt=None):
    title=title.strip()
    if not 1<=len(title)<=100:fail('请输入 1–100 字科研会话名称。')
    src=w.source_info(source);ch=next((v for v in src['channels'] if v['id']==channel),None)
    if not ch:fail('请选择真实公开数据通道。')
    cfg=None
    if model_id:
        try:cfg=w.saved_inference.prepare(model_id,source)
        except (ValueError,KeyError,TypeError,OSError) as e:fail(str(e)[:300])
    c={'schema':1,'id':str(uuid4()),'title':title,'created':w.now(),'updated':w.now(),'source':{k:src[k] for k in ('id','kind','label')},
       'channel':ch,'source_manifest':w.manifest(src)['source'],'model':cfg,'turns':[],'draft':None}
    if adopt:
        r=adopt
        if not source_equal(c,r):fail('该实验记录的数据已改变，不能导入。',409)
        steps=[]
        for s in r['steps']:
            k=s['tool']
            if verified_step(r,k)[1]=='verified' and step_matches(c,r,k):
                steps.append({'tool':k,'action':'import','state':'reused','ref':make_ref(r,s)})
            else:steps.append({'tool':k,'action':'import','state':'unavailable','error':'原记录未完成或摘要/配置不匹配。'})
        if not any(s.get('ref') for s in steps):fail('该实验没有可核验的已完成证据。')
        c['turns'].append({'id':str(uuid4()),'number':1,'created':r['created'],'finished':w.now(),'question':r['question'],'effective_question':r['question'],
                           'planner':'imported','state':'completed' if all(s['state']=='reused' for s in steps) else 'partial','run_id':r['id'],'steps':steps,'notes':['从已有科研 Agent 实验导入，未重新运行任何工具。']})
    with LOCK:
        DIR.mkdir(parents=True,exist_ok=True)
        if sum(1 for _ in DIR.glob('*.json'))>=MAX_CASES:fail('本机会话已达100个上限。')
        save(c)
    return view(c)
def adopt(run_id,title):
    r=record(run_id)
    if any(s['state']=='running' for s in r['steps']):fail('实验正在执行，请完成后导入。',409)
    src=w.source_info(r['source']['id']);ch=r.get('channel')
    if not ch:ch=src['channels'][0] if src['channels'] else None
    if not ch:fail('原记录没有可用通道。')
    return create(title or '续接 · '+r['source']['id'],r['source']['id'],ch['id'],(r['manifest'].get('saved_model') or {}).get('id',''),r)
def plan(cid,question,mode,reuse):
    question=question.strip()
    if not 1<=len(question)<=220:fail('请输入1–220字本轮任务。')
    with LOCK:
        if cid in ACTIVE:fail('当前轮仍在执行。',409)
        c=checked(cid);require_source(c)
        if len(c['turns'])>=MAX_TURNS:fail('本会话已达到50轮上限。')
        latest=find_latest(c)
        try:tools,vmd,notes,review=choose(question,mode,c['source']['kind'],bool(c['turns']),latest)
        except ValueError as e:fail(str(e))
        force=not reuse or bool(re.search(r'重新|重跑|重新计算|重新执行|再跑',question))
        steps=[]
        for k in tools:
            prev=latest.get(k)
            may_reuse=prev and (review or (not force and k!='refs' and (k!='signal' or prev['vmd']==vmd)))
            steps.append({'tool':k,'action':'reuse' if may_reuse else 'run','state':'planned','ref':prev['ref'] if may_reuse else None,
                          'from_turn':prev['turn'] if may_reuse else None})
        context=[{'turn':t['number'],'question':t['question'][:80]} for t in c['turns'][-2:]]
        # New question first; use verified method/channel cues, never public labels or predicted classes.
        effective=question
        cues=[]
        if not review:
            for step in steps:
                if step['action']!='reuse' or step['tool'] not in ('signal','model'):continue
                v,_=verify(c,step['ref'])
                if not v:continue
                o=v[1]['output']
                cue=('信号通道：'+str(o['meta']['channel'])) if step['tool']=='signal' else ('模型方法：'+str(o['method']))
                cues.append({'tool':step['tool'],'ref':step['ref'],'cue':cue[:36]})
            blocks=[question]+(['上文任务：'+context[-1]['question'][:50]] if context else [])+([x['cue'] for x in cues] if 'refs' in tools else [])
            effective='\n'.join(blocks)[:315]
        d={'id':str(uuid4()),'number':len(c['turns'])+1,'created':w.now(),'question':question,'effective_question':effective,
           'context':context,'context_evidence':cues,'planner':VERSION,'mode':mode,'prefer_reuse':bool(reuse),'vmd':vmd,'steps':steps,'notes':notes,
           'plan_sha256':None,'state':'planned'}
        d['plan_sha256']=w.digest({k:v for k,v in d.items() if k!='plan_sha256'})
        c['draft']=d;save(c);return view(c)
def execute(cid,plan_id):
    with LOCK:
        if cid in ACTIVE:fail('当前会话正在执行。',409)
        c=checked(cid);require_source(c);d=c.get('draft')
        if not d or d['id']!=plan_id:fail('计划已变更或已执行，请重新生成。',409)
        if d['plan_sha256']!=w.digest({k:v for k,v in d.items() if k!='plan_sha256'}):fail('计划校验失败。',409)
        for step in d['steps']:
            if step['action']=='reuse':
                v,state=verify(c,step['ref'])
                if not v:fail('历史证据不再通过校验，请重新规划。',409)
        t={**d,'state':'running','started':w.now(),'run_id':None}
        for step in t['steps']:step['state']='reused' if step['action']=='reuse' else 'waiting'
        c['turns'].append(t);c['draft']=None;save(c);ACTIVE.add(cid)
    fresh=[s['tool'] for s in t['steps'] if s['action']=='run']
    try:
        if fresh:
            try:
                # Use the original whitelist, source, model and archive pipeline.
                r=w.start(t['effective_question'],c['source']['id'],c['channel']['id'],json.dumps(fresh),bool(t['vmd'] and 'signal' in fresh),
                          'manual','',x_local='1',model_id=c['model']['id'] if c['model'] and 'model' in fresh else '')
                with LOCK:t['run_id']=r['id'];save(c)
                if not source_equal(c,r) or ('model' in fresh and not model_equal(c,r)):fail('数据或模型与会话固定配置不一致。',409)
                for s in t['steps']:
                    if s['action']!='run':continue
                    with LOCK:s['state']='running';save(c)
                    out=w.step(r['id'],s['tool'],x_local='1')
                    with LOCK:
                        if out['state']=='done':
                            rec=record(r['id']);ref=make_ref(rec,out)
                            if verify(c,ref)[0]:s.update(state='done',ref=ref,seconds=out['seconds'])
                            else:s.update(state='error',error='新证据归档校验失败。')
                        else:s.update(state='error',error=out.get('error','工具未完成。'),seconds=out.get('seconds'))
                        save(c)
            except (ValueError,OSError,HTTPException,KeyError,TypeError) as e:
                reason=str(e.detail) if isinstance(e,HTTPException) else type(e).__name__
                with LOCK:
                    for s in t['steps']:
                        if s['state'] in ('waiting','running'):s.update(state='error',error=reason[:300])
                    save(c)
        with LOCK:
            t['state']='completed' if all(s['state'] in ('done','reused') for s in t['steps']) else 'partial'
            t['finished']=w.now();save(c)
    finally:
        with LOCK:ACTIVE.discard(cid)
    return detail(cid)
