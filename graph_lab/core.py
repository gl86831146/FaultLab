"""Bounded evidence-graph retrieval, not a Microsoft GraphRAG implementation.

Entities are typed, normalized domain terms. Edges are text-supported surface relations
or explicitly labelled sentence co-mentions. Every edge has a source sentence.
No API, learned extractor, inferred facts or external graph service is required.
"""
from collections import defaultdict, Counter
from threading import RLock
import re
from rag_lab import retriever as r, rerank
from . import ontology as ont

VERSION = 'local-typed-evidence-graph-v2'
LEGACY_VERSION = 'local-evidence-graph-v1'
CO = '同句共现'
# Conservative surface patterns between adjacent matched entity mentions.
# The exact source sentence remains the authority; labels are not validated facts.
# Strict local surface rules. No arbitrary words between the entities.
# Generic glosses like "method based on an improved" are permitted, but
# equipment/fault subjects are rejected for method predicates below.
METHOD = r'(?:(?:analysis |diagnosis |detection |prediction |processing )?(?:method|model|algorithm|approach|technique|network|framework|system) )?'
COPULA = r'(?:(?:is|are|was|were|can be|has been|have been) )?'
MOD = r'(?:(?:a|an|the) )?(?:(?:improved|optimized|modified|adaptive|enhanced|traditional|proposed) )?'
REL = (
    ('用于', METHOD+COPULA+r'(?:used|applied|employed|utilized) (?:to|for|in) '+MOD+r'|'+METHOD+r'(?:is |are )?(?:designed|developed) for '+MOD+r'|(?:方法|模型|算法|技术)?(?:用于|应用于|用来|可用于)'),
    ('基于', METHOD+COPULA+r'(?:based on) '+MOD+r'|(?:方法|模型|算法|技术|分析方法)?(?:基于|源自)(?:改进的|优化的|自适应的)?'),
    ('相关', COPULA+r'(?:associated|correlated|related) (?:with|to) '+MOD+r'|(?:与|和)?(?:相关于|关联于)'),
    ('使用', METHOD+r'(?:uses?|employs?|adopts?|utilizes?) '+MOD+r'|(?:方法|模型|算法)?(?:使用|采用|利用)'),
    ('提取自', COPULA+r'(?:extracted|obtained|derived) from '+MOD+r'|(?:提取自|来源于|来自)'),
    ('对比', COPULA+r'compared (?:with|to) '+MOD+r'|(?:对比|比较)'),
    ('包含', METHOD+r'(?:includes?|contains?|consists of|comprises?) '+MOD+r'|(?:包括|包含)'),
    ('检测', METHOD+r'(?:detects?|identifies?|recognizes?|diagnoses?) '+MOD+r'|(?:方法|模型|算法)?(?:检测|识别|诊断)'),
    ('产生', r'(?:produces?|causes?|generates?|results? in) '+MOD+r'|(?:产生|导致|引起)'),
    ('表征', r'(?:characterizes?|represents?|describes?|indicates?) '+MOD+r'|(?:表征|表示|反映)'),
    ('测量', r'(?:measures?|records?|monitors?) '+MOD+r'|(?:测量|记录|监测)'),
    ('预测', METHOD+r'(?:predicts?|estimates?) '+MOD+r'|(?:方法|模型|算法)?(?:预测|估计)'),
)
RULES = [(name, re.compile(pattern, re.I)) for name, pattern in REL]
# Do not create affirmative directed edges from explicitly negative, conditional,
# comparative-question, or speculative statements. Co-mention remains visible.
NEG = re.compile(r'\b(?:not|no|never|without|cannot|unable|fails?|rather than|may|might|whether|if|unlikely|hypothetical)\b|未能|不能|并非|不是|不用于|没有|无法|可能|是否|假设|若', re.I)
SENTENCE = re.compile(r'(?<=[。！？；])|(?<=[.!?;])\s+(?=[A-Z\u4e00-\u9fff])')
METHOD_TYPES={'分析与模型','任务与评价'}
def admissible(a,b,label):
    ta,tb=ont.entity_type(a),ont.entity_type(b)
    if label in {'基于','使用'}:
        return ta in METHOD_TYPES|{'信号与特征'} and tb not in {'故障与状态','设备与部件','工况与参数'}
    if label in {'用于','检测','预测'}:
        return ta in METHOD_TYPES|{'信号与特征','数据与基准'} and tb!='设备与部件'
    if label=='提取自':
        return ta=='信号与特征' or ont.name(a)=='特征提取'
    if label=='测量':
        return ta in {'设备与部件','分析与模型'} and tb in {'信号与特征','工况与参数'}
    if label=='产生':
        return ta in {'设备与部件','故障与状态','分析与模型'} and tb in {'故障与状态','信号与特征'}
    if label=='表征':
        return ta=='信号与特征'
    return True

def explicit_relation(a,b,gap,sentence):
    if a==b or len(gap)>100 or NEG.search(sentence):
        return None
    # Preserve precise matched words in normalized form and prevent accidental
    # concatenation across a comma, citation, list, or clause.
    candidate=gap.strip()
    for label,pattern in RULES:
        if pattern.fullmatch(candidate+' ') or pattern.fullmatch(candidate):
            if admissible(a,b,label):return label
    return None
# Frozen V1 rules for the established optional search route. V2 is benchmarked
# separately; don't silently substitute a different ranked retrieval policy.
LEGACY_RULES = [(label,re.compile(pattern,re.I)) for label,pattern in (
    ('用于', r'(?:\b(?:is|are|was|were|can be)\s+)?(?:used|applied|employed|utilized)\s+(?:to|for|in)\b|用于|应用于|用来|可用于'),
    ('基于', r'\b(?:is|are|was|were)?\s*(?:based on|derived from)\b|基于|源自'),
    ('相关', r'\b(?:is|are|was|were)\s+(?:associated|correlated|related)\s+(?:with|to)\b|与.{0,4}相关|关联于|相关于'),
    ('使用', r'\b(?:uses?|employs?|adopts?|utilizes?)\b|使用|采用|利用'),
    ('提取自', r'\b(?:is|are|was|were)\s+(?:extracted|obtained|derived)\s+from\b|提取自|来自'),
    ('对比', r'\b(?:is|are|was|were)?\s*compared\s+(?:with|to)\b|对比|比较'),
    ('包含', r'\b(?:includes?|contains?|consists of|comprises?)\b|包括|包含|由.{0,10}组成'),
    ('检测', r'\b(?:detects?|identifies?|recognizes?|diagnoses?)\b|检测|识别|诊断'),
    ('产生', r'\b(?:produces?|causes?|generates?|results? in)\b|产生|导致|引起'),
    ('表征', r'\b(?:characterizes?|represents?|describes?|indicates?)\b|表征|表示|反映'),
)]
LEGACY_NEG = re.compile(r'\b(?:not|no|never|without|cannot|unable|fails?|rather than)\b|未能|不能|并非|不是|不用于|没有|无法',re.I)
LEGACY_SENTENCE = re.compile(r'(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z\u4e00-\u9fff])')
BROAD = r.BROAD
LOCK = RLock()
_CACHE = {}


def mentions(text,legacy=False):
    norm = r.normalized(text)
    # Resolve overlapping aliases; retain the longest match, then the earlier one.
    spans = sorted(((m.start(), m.end(), j) for j, p in enumerate(r.PATTERNS if legacy else ont.PATTERNS)
                    for m in p.finditer(norm)), key=lambda x:(x[0], -(x[1]-x[0]), x[2]))
    out = []
    for span in spans:
        if not out or span[0] >= out[-1][1]:
            out.append(span)
    if legacy:return norm,out
    # Merge adjacent long-form/parenthesized acronym aliases of the same entity.
    merged=[]
    for start,end,j in out:
        if (merged and merged[-1][2]==j and re.fullmatch(r'\s*\(\s*',norm[merged[-1][1]:start])
                and re.match(r'\s*\)',norm[end:])):
            close=re.match(r'\s*\)',norm[end:]).end()
            merged[-1]=(merged[-1][0],end+close,j)
        else:merged.append((start,end,j))
    return norm, merged


class EvidenceGraph:
    def __init__(self, idx, legacy=False):
        self.idx = idx
        self.legacy = legacy
        self.version = LEGACY_VERSION if legacy else VERSION
        self.nodes = defaultdict(set)
        self.edges = defaultdict(dict)
        self.matches = defaultdict(dict)
        self.adj = defaultdict(list)
        for row, (_, _, text) in enumerate(idx.rows):
            # Bibliography-only segments are poor relation evidence.
            if r.reference_penalty(text) < .7:
                continue
            for sentence in (LEGACY_SENTENCE if legacy else SENTENCE).split(text):
                sentence = sentence.strip()
                if not sentence or len(sentence) > 700:
                    continue
                norm, spans = mentions(sentence,legacy)
                entities = sorted({j for _,_,j in spans})
                for j in entities:
                    self.nodes[j].add(row)
                if not 2 <= len(entities) <= 10:
                    continue
                for i, (left, end, a) in enumerate(spans[:-1]):
                    start, right, b = spans[i+1]
                    gap = norm[end:start]
                    if legacy:
                        label=next((name for name,pattern in LEGACY_RULES if pattern.fullmatch(gap.strip())),None) if a!=b and len(gap)<=85 and not LEGACY_NEG.search(norm) else None
                    else:label=explicit_relation(a,b,gap,norm)
                    if label:
                        self.add(a,b,label,row,sentence,{'subject_alias':norm[left:end],
                                 'predicate':gap.strip(),'object_alias':norm[start:right]})
                # Co-mention is symmetric and never implies a semantic or causal fact.
                for i,a in enumerate(entities):
                    for b in entities[i+1:]:
                        self.add(a,b,CO,row,sentence)
        for edge in self.edges:
            a,b,_ = edge
            self.adj[a].append((b,edge))
            self.adj[b].append((a,edge))

    def add(self,a,b,label,row,sentence,matched=None):
        if a!=b:
            self.edges[a,b,label].setdefault(row,sentence)
            if matched:self.matches[a,b,label].setdefault(row,matched)

    def page_keys(self,rows):
        # Overlapping chunks from the same page are not independent evidence.
        return {(self.idx.rows[row][0],self.idx.rows[row][1]) for row in rows}

    def support(self,edge,kind):
        rows=[row for row in self.edges[edge] if self.allowed(row,kind)]
        pages=self.page_keys(rows)
        return {'pages':len(pages),'documents':len({d for d,_ in pages})}

    def allowed(self,row,kind):
        d,_,_=self.idx.rows[row]
        return kind=='全部' or self.idx.files[d]['kind']==kind

    def source(self,row,sentence=None):
        d,p,t=self.idx.rows[row]
        return dict(**self.idx.files[d],page=p,text=t if sentence is None else sentence)

    def options(self,kind='全部'):
        out=[]
        for j,rows in sorted(self.nodes.items(),key=lambda x:(-len(x[1]),x[0])):
            scoped=[row for row in rows if self.allowed(row,kind)]
            if not scoped:continue
            pages=self.page_keys(scoped)
            out.append({'id':ont.name(j),'type':ont.entity_type(j),'aliases':ont.GROUPS[j][1:],
                        'mentions':len(scoped),'pages':len(pages),'documents':len({d for d,_ in pages})})
        return out

    def seeds(self,q,kind):
        _,m=mentions(q[:500],self.legacy)
        ids={j for _,_,j in m if j in self.nodes and any(self.allowed(x,kind) for x in self.nodes[j])}
        return sorted(ids,key=lambda j:(ont.GROUPS[j][0] in BROAD,len(self.nodes[j]),j))[:5]

    def neighbors(self,node,kind):
        out=[]
        for target,edge in self.adj[node]:
            a,b,label=edge
            ev=[x for x in self.edges[edge] if self.allowed(x,kind)]
            if not ev:continue
            # Prefer explicit predicates, selective targets and repeated evidence.
            weight=(1.0 if label!=CO else .54)*(0.36 if ont.GROUPS[target][0] in BROAD else 1.)
            weight*=1+min(len(ev) if self.legacy else len(self.page_keys(ev)),4)*.08
            out.append((weight,target,edge,ev))
        return sorted(out,key=lambda x:(-x[0],x[1],x[2]))[:9]

    def describe(self,source,target,edge,row,kind):
        a,b,label=edge
        name=lambda x:ont.GROUPS[x][0]
        return {'from':name(source),'to':name(target),'relation':label,
                'subject':name(a),'object':name(b),
                'direction':'undirected' if label==CO else 'forward' if source==a else 'reverse',
                'subject_type':ont.entity_type(a),'object_type':ont.entity_type(b),
                'extraction':'co_mention' if label==CO else ('legacy_surface_candidate' if self.legacy else 'typed_surface_candidate'),
                'matched':self.matches.get(edge,{}).get(row),'support':self.support(edge,kind),
                'evidence':self.source(row,self.edges[edge][row])}

    def paths(self,seeds,kind,depth=2):
        """Beam-limited 1-2 edge traversal with scoped, auditable evidence."""
        for seed in seeds:
            queue=[(1.,seed,(seed,),[])]
            for hop in range(depth):
                nxt=[]
                for score,node,visited,path in queue:
                    for w,target,edge,rows in self.neighbors(node,kind):
                        if target in visited:continue
                        # Second-hop evidence can be a different page, demonstrating real expansion.
                        prev=path[-1]['evidence'] if path else None
                        rows=sorted(rows,key=lambda row:(bool(prev and self.source(row)['name']==prev['name'] and self.source(row)['page']==prev['page']),row))
                        row=rows[0]
                        step=self.describe(node,target,edge,row,kind)
                        full=path+[step]
                        weight=score*w*(.82 if hop else 1.)
                        if ont.GROUPS[seed][0] in BROAD:weight*=.72 if not hop else 1.
                        yield weight,row,full
                        nxt.append((weight,target,visited+(target,),full))
                queue=sorted(nxt,key=lambda x:(-x[0],x[1],x[2]))[:7]

    def explore(self,term,kind):
        seeds=self.seeds(term,kind)
        paths=sorted(self.paths(seeds,kind),key=lambda x:(len(x[2]),-x[0],x[1]))
        chosen=[];seen=set()
        # Show both direct and extended paths, not 40 redundant one-hop edges.
        for depth,limit in [(1,10),(2,10)]:
            for _,_,path in paths:
                if len(path)!=depth:continue
                key=tuple((x['from'],x['relation'],x['to']) for x in path)
                if key in seen:continue
                seen.add(key);chosen.append(path);limit-=1
                if limit<=0:break
        eligible=[edge for edge,ev in self.edges.items() if any(self.allowed(row,kind) for row in ev)]
        return {'version':self.version,'entities':self.options(kind),'edge_count':len(eligible),
                'explicit_count':sum(edge[2]!=CO for edge in eligible),'seeds':[ont.GROUPS[j][0] for j in seeds],
                'extraction_method':'typed-bilingual-rules',
                'entity_types':dict(Counter(n['type'] for n in self.options(kind))),
                'paths':chosen,'scope':kind}


def engine(idx=None,legacy=False):
    idx=idx if idx is not None else r.kb.index
    with LOCK:
        current=_CACHE.get(legacy)
        if current is None or current.idx is not idx:
            _CACHE[legacy]=EvidenceGraph(idx,legacy=legacy)
        return _CACHE[legacy]


def search(q,kind='全部',idx=None):
    """Retain established V1 graph ranking until the enhanced graph passes evaluation."""
    return _search(q,kind,idx,legacy=True)


def search_enhanced(q,kind='全部',idx=None):
    """Evaluation-only V2 graph retrieval candidate; not the active QA route."""
    return _search(q,kind,idx,legacy=False)


def _search(q,kind,idx,legacy):
    """Original RRF plus up to two graph-selected distinct evidence pages.
    No recognized entity or weak base retrieval -> retain base, never force a match.
    Graph scores are ranking weights, not probabilities.
    """
    idx=idx if idx is not None else r.kb.index
    base=rerank.search(q,kind,idx)
    g=engine(idx,legacy=legacy);seeds=g.seeds(q,kind)
    if not base or not seeds:
        return [dict(x,retriever=g.version,graph_origin='baseline',graph_path=[]) for x in base]
    seen={(x['name'],x['page']) for x in base}
    best={}
    for score,row,path in g.paths(seeds,kind):
        source=g.source(row);key=source['name'],source['page']
        if key in seen:continue
        # Prefer two-hop paths and distinct original evidence pages.
        weight=score*(1.16 if len(path)==2 else 1.)
        prior=best.get(key)
        if prior is None or weight>prior[0]:
            best[key]=(weight,row,path)
    graph_hits=[]
    for score,row,path in sorted(best.values(),key=lambda x:(-x[0],x[1]))[:2]:
        h=g.source(row);h.update(terms=[path[0]['from'],path[-1]['to']],retriever=g.version,
                                 graph_origin='graph',graph_path=path,graph_score=round(score,5))
        graph_hits.append(h)
    n=5-len(graph_hits)
    out=[dict(x,retriever=g.version,graph_origin='baseline',graph_path=[]) for x in base[:n]]
    return out+graph_hits
