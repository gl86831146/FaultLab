"""Independent comparison against the pre-existing page-level annotations."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,time
from . import core
from . import models as m
from rag_lab import evaluate as baseline
from rag_lab import rerank

RESULT=m.ASSETS/'latest_evaluation.json'
def evaluate(idx=None,progress=None):
    idx=idx if idx is not None else core.kb.index
    cases,_=baseline.suite(idx);results=[]
    for j,c in enumerate(cases,1):
        gold={(h['name'],h['page']) for h in c['gold']}
        row={'id':c['id'],'query':c['query'],'split':c['split'],'methods':{}}
        for name,fn in [('fusion',rerank.search),('semantic',core.search)]:
            start=time.perf_counter();hits=fn(c['query'],c['kind'],idx)
            keys=[(h['name'],h['page']) for h in hits]
            rank=next((n+1 for n,k in enumerate(keys) if k in gold),None)
            row['methods'][name]={'hit5':bool(rank) if gold else None,
                'mrr5':1/rank if rank else 0. if gold else None,
                'recall5':len(set(keys)&gold)/len(gold) if gold else None,
                'returned':len(hits),'seconds':round(time.perf_counter()-start,4)}
        results.append(row)
        if progress:progress(j,len(cases))
    summary={}
    for split in ('dev','test','negative'):
        group=[r for r in results if r['split']==split]
        per={}
        for name in ('fusion','semantic'):
            vals=[r['methods'][name] for r in group]
            per[name]={'n':len(vals),'latency_seconds':round(sum(v['seconds'] for v in vals)/max(1,len(vals)),4)}
            if split=='negative':per[name]['no_hit_count']=sum(v['returned']==0 for v in vals)
            else:
                for k in ('hit5','mrr5','recall5'):per[name][k]=round(sum(v[k] for v in vals)/max(1,len(vals)),4)
        summary[split]=per
    return {'created':datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),
        'library_sha256':core.fingerprint(idx),'model_signature':m.SIGNATURE,'version':core.VERSION,
        'summary':summary,'cases':results,'limitations':'现有小型页码标注，非独立外部基准；不能证明答案忠实性或图谱事实，库外检索不等于拒答。'}
def save(result):
    RESULT.parent.mkdir(parents=True,exist_ok=True)
    tmp=RESULT.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),'utf8');os.replace(tmp,RESULT)
def latest(idx=None):
    try:
        data=json.loads(RESULT.read_text('utf8'))
        if data['library_sha256']!=core.fingerprint(idx if idx is not None else core.kb.index) or data['model_signature']!=m.SIGNATURE or data['version']!=core.VERSION:return None
        return {k:data[k] for k in ('created','summary','limitations')}
    except (OSError,ValueError,KeyError,TypeError):return None
