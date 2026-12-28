"""V1.3: independent local rank fusion. No evaluation cases or labels at inference."""
from collections import Counter, defaultdict
import math,re
import numpy as np
from . import retriever as r

VERSION='local-rrf-page-v1.3'
DEPTH=48

def search(q,kind='全部',idx=None):
    idx=idx or r.kb.index
    if not idx.rows:return []
    e=r.engine(idx)
    q=r.normalized(q[:500])
    matched=[j for j,p in enumerate(r.PATTERNS) if p.search(q)]
    original=Counter(r.kb.tokens(q))
    weights={k:min(2,1+math.log(v)) for k,v in original.items()}
    for j in matched:
        for token in set(r.kb.tokens(r.normalized(' '.join(r.GROUPS[j])))):
            weights[token]=max(weights.get(token,0),.18 if r.GROUPS[j][0] in r.BROAD else .55)
    bm=np.zeros(len(e.vec.vocabulary_),np.float32)
    tf=np.zeros(len(idx.vocab),np.float32)
    for token,w in weights.items():
        pos=e.vec.vocabulary_.get(token)
        if pos is not None:bm[pos]=w
        pos=idx.vocab.get(token)
        if pos is not None:tf[pos]=w*min(6,idx.idf[pos])
    if not bm.any() or not tf.any():return []
    tf/=np.linalg.norm(tf)
    latent=idx.basis@tf
    latent/=max(np.linalg.norm(latent),1e-9)
    lex=e.bm@bm
    cosine=idx.x@tf
    dense=idx.dense@latent
    scope=np.ones(len(lex),bool) if kind=='全部' else e.kinds==kind
    if not scope.any():return []
    peak=float(lex[scope].max())
    if peak<=0:return []
    # Weak overlap without a recognized domain concept warrants abstention.
    if not matched and len(original)>=5:
        positions=[e.vec.vocabulary_[t] for t in original if t in e.vec.vocabulary_]
        if not positions:return []
        overlap=e.bm[:,positions].getnnz(axis=1)
        scope &= overlap>=max(2,math.ceil(.18*len(original)))
    valid=scope & (cosine>.018) & (lex>=max(1.5,.055*peak))
    coverage=np.zeros(len(lex))
    if matched:
        importance=e.concept_weight[matched]
        coverage=e.concepts[:,matched]@importance/importance.sum()
        valid &= coverage>0
    ranks=defaultdict(dict)
    for name,values in [('bm25',lex),('tfidf',cosine),('lsa',dense)]:
        ids=np.flatnonzero(scope & (values>0))
        for rank,i in enumerate(ids[np.argsort(-values[ids],kind='stable')[:DEPTH]],1):
            if valid[i]:ranks[int(i)][name]=rank
    pages=defaultdict(list)
    for i,rr in ranks.items():
        # Weighted reciprocal rank fusion avoids mixing raw BM25 and cosine scales.
        fusion=sum(w*21/(20+rr[k]) for k,w in [('bm25',.5),('tfidf',.3),('lsa',.2)] if k in rr)
        d,p,t=idx.rows[i]
        quality=(.45*fusion+.24*lex[i]/peak+.23*coverage[i]+.08*cosine[i])*e.penalty[i]
        pages[d,p].append((float(quality),i))
    candidates=[]
    for (d,p),parts in pages.items():
        parts.sort(key=lambda pair:(-pair[0],pair[1]))
        score,i=parts[0]
        # Bound the benefit for long pages. Keep the best original chunk for citation.
        support=.08*parts[1][0] if len(parts)>1 else 0
        candidates.append((score+support,i,d,p,support))
    counts=Counter()
    out=[]
    for score,i,d,p,support in sorted(candidates,key=lambda x:(-x[0],x[1])):
        if counts[d]>=3:continue
        counts[d]+=1
        out.append(dict(**idx.files[d],page=p,text=re.sub(r'[\x00-\x1f]+',' ',idx.rows[i][2]).strip(),retriever=VERSION,
                        terms=[r.GROUPS[j][0] for j in matched if e.concepts[i,j]],
                        rank_score=round(score,6),ranks=ranks[i],support=round(support,5),
                        reference_penalty=float(e.penalty[i])))
        if len(out)==5:break
    return out
