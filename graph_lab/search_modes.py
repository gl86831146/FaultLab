"""Query-aware local and community retrieval for the enhanced evidence graph.

Both modes are opt-in. Ranked context is always an original indexed chunk with
its real document and page, never a generated community claim. Fusion is a
relevance gate and supplies the leading evidence; graph additions are bounded.
No API, semantic model assets, evaluation labels or persistence needed.
"""
from collections import Counter, defaultdict
from math import log
import numpy as np

from . import core, community, ontology as ont
from rag_lab import retriever as r, rerank

LOCAL_VERSION='graph-local-query-v1'
GLOBAL_VERSION='graph-global-community-v1'
TOP_K=5


class QueryEvidence:
    def __init__(self,q,kind,idx):
        if kind not in community.SCOPES:
            raise ValueError('请选择有效文献范围。')
        self.idx=idx
        self.kind=kind
        self.q=q[:500].strip()
        self.rank_q=self.q
        self.expanded=[]
        self.base=rerank.search(self.q,kind,idx) if self.q else []
        # The existing bilingual retrieval vocabulary maps "fault detection"
        # to 异常检测 but lacks the exact Chinese alias 故障检测. Retry only
        # this documented synonym when the unmodified query has no hits; keep
        # all original words, and never broaden to a generic device-only query.
        if not self.base and '故障检测' in self.q and len(self.q)<=460:
            self.expanded=['异常检测','fault detection']
            self.rank_q=self.q+'；'+'；'.join(self.expanded)
            self.base=rerank.search(self.rank_q,kind,idx)
        self.graph=core.engine(idx) if self.base else None
        self.seeds=self.graph.seeds(self.rank_q,kind) if self.graph else []
        self.score=np.zeros(len(idx.rows),dtype=np.float32)
        self.lexical=np.zeros(len(idx.rows),dtype=np.float32)
        self.seed_strength={}
        if not self.base:return
        g=self.graph
        h=r.engine(idx)
        normalized=r.normalized(self.rank_q)
        weights={tok:min(2.,1.+log(n)) for tok,n in Counter(r.kb.tokens(normalized)).items()}
        # Bilingual aliases expand the query, with broad terms downweighted.
        for seed in self.seeds:
            broad=ont.name(seed) in core.BROAD
            self.seed_strength[seed]=.25 if broad else 1.
            for token in set(r.kb.tokens(r.normalized(' '.join(ont.GROUPS[seed])))):
                weights[token]=max(weights.get(token,0.),.18 if broad else .48)
        vec=np.zeros(len(h.vec.vocabulary_),dtype=np.float32)
        for token,w in weights.items():
            pos=h.vec.vocabulary_.get(token)
            if pos is not None:vec[pos]=w
        mask=np.asarray([g.allowed(i,kind) for i in range(len(idx.rows))],dtype=bool)
        raw=np.asarray(h.bm@vec).ravel()
        peak=float(raw[mask].max()) if mask.any() else 0.
        if peak<=0:return
        self.lexical=np.where(mask,raw/peak,0.)
        coverage=np.zeros(len(idx.rows),dtype=np.float32)
        for seed,w in self.seed_strength.items():
            for row in g.nodes[seed]:
                if mask[row]:coverage[row]+=w
        total=sum(self.seed_strength.values())
        if total:coverage/=total
        self.score=np.where(mask,(.72*self.lexical+.28*coverage)*h.penalty,0.)

    def eligible(self,row):
        # A graph link alone cannot manufacture query relevance. Both modes
        # require actual overlap with original or known bilingual query terms.
        return self.lexical[row]>=.07 and self.score[row]>=.08

    def page(self,row):
        d,p,_=self.idx.rows[row]
        return self.idx.files[d]['name'],p

    def matching(self,row,terms=None):
        ids=self.seeds if terms is None else terms
        return [ont.name(j) for j in ids if row in self.graph.nodes.get(j,())]


def _base_hit(hit,version,mode):
    return dict(hit,retriever=version,graph_origin='baseline',graph_mode=mode,graph_path=[])


def _assemble(ctx,extras,version,mode,keep):
    """Preserve leading fusion pages, then diverse graph-selected pages,
    fill any empty slots from fusion. Return no duplicate document/page.
    """
    prefix=[_base_hit(h,version,mode) for h in ctx.base[:keep]]
    out=list(prefix)
    seen={(h['name'],h['page']) for h in prefix}
    for hit in extras:
        key=hit['name'],hit['page']
        if key in seen:continue
        out.append(hit);seen.add(key)
        if len(out)==TOP_K:break
    for hit in ctx.base[keep:]:
        if len(out)==TOP_K:break
        key=hit['name'],hit['page']
        if key not in seen:
            out.append(_base_hit(hit,version,mode));seen.add(key)
    if ctx.expanded:
        out=[dict(h,graph_query_expansion=ctx.expanded) for h in out]
    return out


def _local_expansion(ctx):
    """Beam-limited query-aware one/two-hop traversal. Pick the most relevant
    actual witness for each edge, not simply the earliest page in the graph.
    """
    g=ctx.graph
    best={}
    prefix={(h['name'],h['page']) for h in ctx.base[:3]}
    for seed in ctx.seeds:
        queue=[(1.,seed,(seed,),[])]
        for hop in range(2):
            nxt=[]
            for strength,node,visited,path in queue:
                # The underlying enhanced graph retains relation direction and
                # scope. Candidate ordering includes query-target relevance.
                for weight,target,edge,rows in g.neighbors(node,ctx.kind):
                    if target in visited:continue
                    rows=sorted(rows,key=lambda row:(-float(ctx.score[row]),row))
                    row=rows[0]
                    target_bonus=.08 if target in ctx.seeds else 0.
                    link=strength*weight*(.77 if hop else 1.)
                    step=g.describe(node,target,edge,row,ctx.kind)
                    full=path+[step]
                    # Require query-relevant final witness. An intermediate
                    # edge may serve as context, but never as unstated proof.
                    if ctx.eligible(row) and ctx.page(row) not in prefix:
                        score=.72*float(ctx.score[row])+.20*min(link,1.5)/1.5+target_bonus
                        key=ctx.page(row)
                        prior=best.get(key)
                        if prior is None or score>prior[0]:
                            best[key]=(score,row,full)
                    nxt.append((link,target,visited+(target,),full))
            queue=sorted(nxt,key=lambda x:(-x[0],x[1],x[2]))[:6]
    for score,row,path in sorted(best.values(),key=lambda x:(-x[0],x[1]))[:2]:
        source=g.source(row)
        source.update(retriever=LOCAL_VERSION,graph_origin='graph',graph_mode='local',
                      graph_path=path,graph_score=round(score,6),
                      terms=ctx.matching(row) or [path[0]['from'],path[-1]['to']])
        yield source


def search_local(q,kind='全部',idx=None):
    idx=idx if idx is not None else r.kb.index
    ctx=QueryEvidence(q,kind,idx)
    if not ctx.base:return []
    extras=list(_local_expansion(ctx)) if ctx.seeds else []
    return _assemble(ctx,extras,LOCAL_VERSION,'local',3)


def _global_candidates(ctx):
    """Score communities by relevant internal evidence and matched members,
    then rank original witness rows within each selected community.
    """
    g=ctx.graph
    reports=community.report(ctx.kind,ctx.idx)['communities']
    _,weights,pairs=community.projection(g,ctx.kind)
    name_to_id={ont.name(j):j for j in g.nodes}
    prefix={(h['name'],h['page']) for h in ctx.base[:2]}
    base_rank={(h['name'],h['page']):1/(i+1) for i,h in enumerate(ctx.base)}
    total_seed=sum(ctx.seed_strength.values()) or 1.
    ranked=[]
    for report in reports:
        members={name_to_id[m['id']] for m in report['members']}
        matched=members & set(ctx.seeds)
        seed_fraction=sum(ctx.seed_strength[j] for j in matched)/total_seed
        # All internal witnesses contribute; not just three display excerpts.
        candidates=defaultdict(list)
        for key,pair in pairs.items():
            if key[0] not in members or key[1] not in members:continue
            for edge,witnesses in pair['witnesses'].items():
                for row,sentence in witnesses.items():
                    if ctx.eligible(row):
                        candidates[row].append((edge,sentence,weights[key]))
        if not candidates:continue
        best_pages={}
        for row,entries in candidates.items():
            key=ctx.page(row)
            # Original row score first; choose the internal edge that best
            # explains this evidence (direct matched seed, then typed relation).
            edge,sentence,w=max(entries,key=lambda x:(len(set(x[0][:2])&matched),
                    x[0][2]!=core.CO,x[2],-len(x[1]),tuple(-j for j in x[0][:2])))
            members_present={j for e,_,_ in entries for j in e[:2]}
            item=(float(ctx.score[row]),row,edge,sentence,members_present)
            prior=best_pages.get(key)
            if prior is None or item[0]>prior[0]:
                best_pages[key]=item
        ordered=sorted(best_pages.values(),key=lambda x:(-x[0],x[1]))
        top=ordered[:3]
        mean=sum(item[0] for item in top)/len(top)
        vote=max((base_rank.get(k,0.) for k in best_pages),default=0.)
        score=.60*mean+.25*seed_fraction+.15*vote
        # Discard themes whose relevant internal evidence is too weak. The
        # cutoff is a fixed heuristic, not a calibrated relevance probability.
        if score<.075:continue
        available=[item for item in ordered if ctx.page(item[1]) not in prefix]
        if available:
            ranked.append((score,report,matched,available))
    ranked.sort(key=lambda x:(-x[0],x[1]['id']))
    if not ranked:return []
    # Only use up to three strong relative matches with concrete evidence.
    cutoff=max(.075,ranked[0][0]*.50)
    return [item for item in ranked if item[0]>=cutoff][:3]


def _global_expansion(ctx):
    g=ctx.graph
    ranked=_global_candidates(ctx)
    seen={(h['name'],h['page']) for h in ctx.base[:2]}
    selected=[]
    positions=[0]*len(ranked)
    # First pass across themes, then additional distinct pages if needed.
    while len(selected)<3:
        progressed=False
        for i,(score,report,matched,available) in enumerate(ranked):
            while positions[i]<len(available):
                _,row,edge,sentence,present=available[positions[i]]
                positions[i]+=1
                key=ctx.page(row)
                if key in seen:continue
                seen.add(key);progressed=True
                a,b,label=edge
                source=g.source(row)
                evidence=g.describe(a,b,edge,row,ctx.kind)
                source.update(retriever=GLOBAL_VERSION,graph_origin='community',graph_mode='global',
                              graph_path=[],terms=ctx.matching(row),
                              graph_community={'id':report['id'],'title':report['title'],
                                  'matched_entities':[ont.name(j) for j in sorted(matched)],
                                  'evidence_entities':[ont.name(j) for j in sorted(present)],
                                  'evidence':evidence,'rank_score':round(score,6)})
                selected.append(source)
                break
            if len(selected)==3:break
        if not progressed:break
    return selected


def search_global(q,kind='全部',idx=None):
    idx=idx if idx is not None else r.kb.index
    ctx=QueryEvidence(q,kind,idx)
    if not ctx.base:return []
    return _assemble(ctx,_global_expansion(ctx),GLOBAL_VERSION,'global',2)
