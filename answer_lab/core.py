"""Archived evaluation over frozen exact retrieval evidence; actual API calls only by consent."""
from pathlib import Path
from datetime import datetime,timezone
from uuid import UUID,uuid4
from threading import RLock
from hashlib import sha256
import json,os,time
import knowledge as kb
from rag_lab import retriever as r,evaluate as retrieval_eval
from . import generation as g,rubric as rubric
ROOT=r.ROOT
DIR=ROOT/'private/answer_evaluations'
LOCK=RLock()
ACTIVE=set()
MAX_RUNS=100
def now():return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')
def digest(x):return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def file_hash(p):return sha256(p.read_bytes()).hexdigest()
def path(run_id):
    if str(UUID(run_id))!=run_id:raise ValueError('无效评估编号。')
    return DIR/(run_id+'.json')
def save(x):
    DIR.mkdir(parents=True,exist_ok=True);p=path(x['id']);tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),'utf8');os.replace(tmp,p)
    return x
def load(run_id):
    p=path(run_id)
    if not p.is_file():raise FileNotFoundError('评估记录不存在。')
    return json.loads(p.read_text('utf8'))
def read(run_id):
    with LOCK:
        x=load(run_id)
        for c in x['cases']:
            if c['state']=='running' and (run_id,c['id']) not in ACTIVE:
                c['state']='interrupted';c['error']='服务中断，未取得可核验结果。若已提交请求，API 仍可能计费。'
        return x
def summary(x):
    rows=x['cases'];done=[c for c in rows if c['state']=='generated'];reviews=[c for c in done if c.get('review')]
    audited={k:sum(c['result']['audit']['state']==k for c in done) for k in ('numbering_valid','model_abstention','missing_refs','invalid_refs','incomplete','empty')}
    refs=[c for c in done if c['result']['audit']['cited_ids']]
    known=[c for c in refs if c['gold']]
    negatives=[c for c in done if c['split']=='negative']
    # Known referenced-page match is only evidence provenance, not correctness.
    m={'total':len(rows),'prepared':sum(c['state']=='ready' for c in rows),'generated':len(done),'local_no_hits':sum(c['state']=='local_no_hits' for c in rows),
       'failed':sum(c['state'] in ('error','interrupted') for c in rows),'running':sum(c['state']=='running' for c in rows),
       'reviewed':len(reviews),'audit':audited,'known_cited_page_count':sum(c['known_cited_page_match'] for c in known),'known_cited_page_n':len(known),
       'negative_generated':len(negatives),'negative_self_reported_abstention':sum(c['result']['audit']['self_reported_abstention'] for c in negatives),
       'usage_reported_count':sum(bool(c['result'].get('usage')) for c in done)}
    usages=[c['result']['usage'].get('total_tokens') for c in done if c['result'].get('usage') and isinstance(c['result']['usage'].get('total_tokens'),int)]
    m['reported_total_tokens']=sum(usages) if usages else None
    m['human_means']={k:round(sum(c['review']['scores'][k] for c in reviews)/len(reviews),3) if reviews else None for k in rubric.DIMENSIONS}
    return m
def public(x):
    return {**x,'metrics':summary(x),'dimensions':rubric.DIMENSIONS}
def prepare():
    idx=kb.index;cases,sources=retrieval_eval.suite(idx)
    if len(idx.files)!=len(sources):raise ValueError('当前题库只标注原有十篇论文；新增资料后须更新评估题库，不能沿用旧库外对照。')
    by_id={c['id']:c for c in cases};method=r.active(idx);fingerprint=r.engine(idx).fingerprint
    rows=[]
    for cid in rubric.ORDER:
        c=by_id[cid];title,criteria,note=rubric.RUBRIC[cid]
        hits=g.clean_hits(r.search(c['query'],c['kind'],method,idx));gold={(a['name'],a['page']) for a in c['gold']}
        rows.append({**c,'title':title,'criteria':criteria,'review_note':note,'hits':hits,'evidence_sha256':digest(hits),
                     'known_retrieved_page_match':any((h['name'],h['page']) in gold for h in hits) if gold else None,
                     'state':'ready' if hits else 'local_no_hits','result':None if hits else g.public(g.no_evidence(hits)),
                     'known_cited_page_match':None,'review':None})
    x={'schema':1,'id':str(uuid4()),'created':now(),'suite_version':rubric.VERSION,'suite_basis':'Existing page-judgments-v1; not an independent external benchmark',
       'library_sha256':fingerprint,'files':len(idx.files),'chunks':len(idx.rows),'retriever':method,'retriever_sha256':file_hash(Path(r.__file__)),
       'generation_sha256':file_hash(Path(g.__file__)),'prompt_version':g.PROMPT_VERSION,'prompt_sha256':g.PROMPT_SHA,
       'model_requested':g.MODEL,'max_tokens_per_case':g.MAX_TOKENS,'rubric_sha256':file_hash(Path(rubric.__file__)),'gold_sources':sources,'cases':rows}
    with LOCK:
        DIR.mkdir(parents=True,exist_ok=True)
        if sum(1 for _ in DIR.glob('*.json'))>=MAX_RUNS:raise ValueError('评估历史已达100份上限。')
        save(x)
    return public(x)
def history():
    with LOCK:
        if not DIR.exists():return []
        out=[]
        for p in sorted(DIR.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                x=read(p.stem)
                out.append({k:x[k] for k in ('id','created','retriever','library_sha256','model_requested')}|{'metrics':summary(x)})
            except (OSError,ValueError,KeyError,TypeError):continue
        return out
def case(x,cid):
    c=next((c for c in x['cases'] if c['id']==cid),None)
    if c is None:raise ValueError('未知题目。')
    return c
def generate_one(run_id,cid,consent):
    import routes
    if consent!='1':raise ValueError('请先确认本题问题和文献片段发送至 DeepSeek，可能产生 API 费用。')
    if routes.offline or not routes.key():raise ValueError('尚未配置可用的正式 DeepSeek 服务；仍可在本地查看证据。')
    receipt=(run_id,cid)
    with LOCK:
        x=load(run_id);c=case(x,cid)
        if c['state']!='ready' or ACTIVE:raise ValueError('本题非待生成状态，或已有评估请求正在执行。不会自动重试。')
        if x['generation_sha256']!=file_hash(Path(g.__file__)) or x['prompt_sha256']!=g.PROMPT_SHA or x['model_requested']!=g.MODEL:
            raise ValueError('生成算法已变化，请新建评估。')
        if digest(c['hits'])!=c['evidence_sha256']:raise ValueError('归档证据已更改，不能继续生成。')
        c.update(state='running',started=now());save(x);ACTIVE.add(receipt)
        q,hits=c['query'],c['hits']
    try:
        result=g.generate(q,hits,'',routes.key())
        with LOCK:
            x=load(run_id);c=case(x,cid)
            gold={(p['name'],p['page']) for p in c['gold']}
            cited=[hits[i-1] for i in result['audit']['cited_ids']]
            c.update(state='generated',result=result,finished=now(),known_cited_page_match=any((h['name'],h['page']) in gold for h in cited) if gold else None)
            save(x)
    except Exception as exc:
        with LOCK:
            x=load(run_id);c=case(x,cid)
            c.update(state='error',finished=now(),error='DeepSeek 未返回可核验结果 · '+routes.remote_error(exc));save(x)
    finally:
        with LOCK:ACTIVE.discard(receipt)
    return public(read(run_id))
def review(run_id,cid,scores,note):
    if set(scores)!=set(rubric.DIMENSIONS) or any(type(v)!=int or v not in (0,1,2) for v in scores.values()):
        raise ValueError('请为四项人工指标各选择 0、1 或 2 分。')
    note=note.strip()
    if not 1<=len(note)<=1500:raise ValueError('请填写人工核对说明（1–1500字）。')
    with LOCK:
        x=load(run_id);c=case(x,cid)
        if c['state']!='generated':raise ValueError('仅可评审真实生成的模型原始回答。')
        c['review']={'scores':scores,'note':note,'reviewer':'local_human','updated':now()}
        save(x)
    return public(read(run_id))
