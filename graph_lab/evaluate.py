"""Read-only comparison against existing locally labeled pages; no API calls."""
from collections import defaultdict
from . import core, search_modes, auto
from rag_lab import evaluate as old, rerank

def evaluate(idx=None):
    idx=idx if idx is not None else core.r.kb.index
    cases,_=old.suite(idx)
    rows=[]
    for c in cases:
        gold={(x['name'],x['page']) for x in c['gold']}
        result={}
        for method,fn in [('fusion',rerank.search),('graph',core.search),('enhanced',core.search_enhanced),('local',search_modes.search_local),('global',search_modes.search_global),('auto',auto.search)]:
            hits=fn(c['query'],c['kind'],idx)
            keys=[(h['name'],h['page']) for h in hits]
            rank=next((i+1 for i,k in enumerate(keys) if k in gold),None)
            result[method]={'route':hits[0]['auto_route'] if method=='auto' and hits else None,'hit5':bool(rank),'rr':1/rank if rank else 0,'recall':len(set(keys)&gold)/len(gold) if gold else None,
                            'returned':len(hits),'graph_hits':sum(h.get('graph_origin')=='graph' for h in hits),
                            'two_hop_hits':sum(len(h.get('graph_path',[]))==2 for h in hits),
                            'community_hits':sum(h.get('graph_origin')=='community' for h in hits),
                            'themes':len({h['graph_community']['id'] for h in hits if h.get('graph_community')})}
        rows.append({'id':c['id'],'split':c['split'],'query':c['query'],'result':result})
    summary={}
    for split in ('dev','test','negative'):
        group=[x for x in rows if x['split']==split];summary[split]={'n':len(group)}
        for method in ('fusion','graph','enhanced','local','global','auto'):
            vals=[x['result'][method] for x in group];n=len(vals)
            summary[split][method]={'hit5':sum(v['hit5'] for v in vals)/n if split!='negative' else None,
                'mrr5':sum(v['rr'] for v in vals)/n if split!='negative' else None,
                'recall5':sum(v['recall'] for v in vals)/n if split!='negative' else None,
                'no_hits':sum(v['returned']==0 for v in vals),'graph_hits':sum(v['graph_hits'] for v in vals),'two_hop_hits':sum(v['two_hop_hits'] for v in vals),
                'community_hits':sum(v['community_hits'] for v in vals),'themes':sum(v['themes'] for v in vals)}
    return {'version':core.VERSION,'active_graph_version':core.LEGACY_VERSION,'summary':summary,'cases':rows,'library_sha256':core.r.engine(idx).fingerprint,
            'limitations':'同一小规模页级标注集，主要评估具体问题，不代表全局综述质量。局部、全局为可选方式，未更改默认检索。社区证据数是逐题选取原文数，不代表结论正确。图谱关系仍需人工复核。'}
