"""Derive local planning hints and process metrics from archived runs."""
from collections import Counter
from fastapi import HTTPException
from workflow_lab import router as w
from report_lab.evidence import source_match
from . import policy

FINISHED = {'complete','needs_review'}
LIMIT = 100

def audit(r):
    a=r['adaptive']
    if (not isinstance(r['created'],str) or not isinstance(r['source']['id'],str)
        or not isinstance(a['remote_enabled'],bool) or type(a['remote_attempts']) is not int
        or a['remote_attempts']<0 or not isinstance(r['steps'],list) or not isinstance(a['extras'],list)):
        raise ValueError('invalid archive fields')
    expected=policy.ALLOWED[a['goal']]
    steps=r['steps']+a['extras']
    if any(s.get('tool') not in expected or not isinstance(s.get('state'),str) for s in steps):
        raise ValueError('invalid step')
    verified=[s for s in steps if policy.verified(s,w.digest)]
    outputs={'signal':'count','model':'rows','refs':'hits'}
    covered={s['tool'] for s in verified if s['tool'] in expected and
             s['output'].get(outputs[s['tool']])}
    invalid=any(s['state']=='done' and not policy.verified(s,w.digest) for s in steps)
    status=a['status']
    if status=='running' and r['id'] not in w.ACTIVE:
        status='interrupted'
    if status not in FINISHED|{'ready','running','interrupted'}:
        raise ValueError('invalid status')
    return dict(id=r['id'],created=r['created'],source=r['source']['id'],kind=r['source']['kind'],
                goal=a['goal'],status=status,mode=r['planner']['type'],version=a['version'],
                actions=len(steps),verified=len(verified),invalid=invalid,
                covered=set(expected)<=covered and not invalid,
                missing=sorted(set(expected)-covered),
                requests=a['remote_attempts'],reused=bool(a.get('memory')),
                recovered=bool(a.get('recovery')),tools=[s['tool'] for s in steps])

def recent():
    # Only read standard UUID run files. No conversation or document contents in output.
    paths=sorted((p for p in w.DIR.glob('*.json') if not p.is_symlink()),key=lambda p:p.stat().st_mtime,reverse=True)
    for path in paths[:LIMIT]:
        try:
            r=w.load(path.stem)
            if 'adaptive' not in r:continue
            if r['id']!=path.stem:raise ValueError('mismatched archive')
            yield r,audit(r)
        except (ValueError,KeyError,TypeError,OSError,HTTPException,AttributeError):
            yield None,None

def metrics(kind,mode):
    if kind not in ('all','bearing','diesel') or mode not in ('all','local','remote'):
        raise HTTPException(400,'无效评测筛选条件。')
    rows=[];skipped=0
    for r,row in recent():
        if row is None:
            skipped+=1
            continue
        if kind!='all' and row['kind']!=kind:continue
        if mode!='all' and bool(r['adaptive']['remote_enabled'])!=(mode=='remote'):continue
        rows.append(row)
    terminal=[x for x in rows if x['status'] in FINISHED or x['status']=='interrupted']
    counts=Counter(x['status'] for x in rows)
    return dict(rows=rows,limit=LIMIT,skipped=skipped,counts=dict(counts),terminal=len(terminal),
                covered=sum(x['covered'] and x['status'] in FINISHED for x in terminal),
                verified=sum(x['verified'] for x in terminal),actions=sum(x['actions'] for x in terminal),
                invalid=sum(x['invalid'] for x in terminal),requests=sum(x['requests'] for x in terminal),
                reused=sum(x['reused'] for x in terminal),recovered=sum(x['recovered'] for x in terminal))

def hint(r,row,source,channel,goal):
    if (row['status'] not in FINISHED or row['invalid']
        or row['source']!=source or row['goal']!=goal or (r.get('channel') or {}).get('id')!=channel
        or row['actions']!=row['verified'] or row['recovered']):
        return None
    order=[s['tool'] for s in r['steps']]
    if sorted(order)!=sorted(policy.ALLOWED[goal]) or not source_match(r):return None
    o=policy.inspect(r,w.digest)
    return dict(id=row['id'],created=row['created'],status=row['status'],order=order,
                check_segment=bool(o['segment_check_ok']),ref_documents=o['ref_documents'],
                digest=w.digest([row['source'],channel,goal,order,
                                 [s['summary_sha256'] for s in r['steps']+r['adaptive']['extras']]]),
                signal_rms=o.get('signal_rms'))

def matches(source,channel,goal):
    result=[]
    for r,row in recent():
        if not row:continue
        try:
            item=hint(r,row,source,channel,goal)
            if item:result.append(item)
        except (KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError):continue
        if len(result)>=5:break
    return result

def select(run_id,source,channel,goal,digest):
    for item in matches(source,channel,goal):
        if item['id']==run_id and item['digest']==digest:return item
    raise HTTPException(409,'历史证据或任务条件已变化，请刷新并重新选择。')
