"""Deterministic weighted community discovery and extractive theme reports.

The undirected projection uses the enhanced evidence graph. Distinct PDF pages
count once per pair; broad/high-frequency entities are normalized by their
scoped page prevalence. Explicit candidate relations increase edge weight, not
confidence. Greedy modularity maximization needs no additional dependency or API.
Reports are graph statistics and representative original sentences, not LLM
summaries or validated domain claims.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from math import sqrt
from threading import RLock

from . import core, ontology as ont

VERSION = 'local-community-modularity-v1'
SCOPES = ('全部','轴承','柴油机','通用')
LOCK = RLock()
_CACHE_GRAPH = None
_CACHE = {}


def projection(graph, kind):
    """Return scoped nodes, weighted undirected pairs and original witnesses."""
    if kind not in SCOPES:
        raise ValueError('未知文献范围。')
    node_pages = {}
    for node, rows in graph.nodes.items():
        pages = graph.page_keys(row for row in rows if graph.allowed(row, kind))
        if pages:
            node_pages[node] = pages
    pairs = {}
    for edge, witnesses in graph.edges.items():
        a,b,label = edge
        scoped = {row: sentence for row,sentence in witnesses.items()
                  if graph.allowed(row,kind)}
        if not scoped:
            continue
        key = tuple(sorted((a,b)))
        pair = pairs.setdefault(key, {'pages':set(), 'explicit_pages':set(), 'witnesses':{}})
        pages = graph.page_keys(scoped)
        pair['pages'].update(pages)
        if label != core.CO:
            pair['explicit_pages'].update(pages)
        pair['witnesses'][edge] = scoped
    weights = {}
    for (a,b), pair in pairs.items():
        # Co-occurrence normalized by marginal page sets. Explicit candidates
        # add 0.5 per distinct explicit evidence page (no probability implied).
        weights[a,b] = (len(pair['pages']) + .5*len(pair['explicit_pages'])) / sqrt(len(node_pages[a])*len(node_pages[b]))
    return node_pages, weights, pairs


def modularity(groups, weights):
    """Weighted undirected modularity, including singleton communities."""
    m = sum(weights.values())
    if not m:
        return 0.
    group_of = {node:i for i,group in enumerate(groups) for node in group}
    degree = Counter()
    within = Counter()
    for (a,b),w in weights.items():
        degree[group_of[a]] += w
        degree[group_of[b]] += w
        if group_of[a] == group_of[b]:
            within[group_of[a]] += w
    return sum(within[i]/m - (degree[i]/(2*m))**2 for i in range(len(groups)))


def partition(nodes, weights):
    """Greedy agglomerative modularity at resolution 1, stable ID tie-break.

    For communities A,B with cross weight wAB and total strengths kA,kB,
    merge gain = wAB/m - kA*kB/(2*m*m). Merge only positive gains.
    This is a deterministic greedy modularity method, not Louvain or Leiden.
    """
    groups = {node:{node} for node in sorted(nodes)}
    adj = {node:{} for node in groups}
    strength = Counter()
    m = sum(weights.values())
    for (a,b),w in weights.items():
        adj[a][b] = adj[b][a] = w
        strength[a] += w
        strength[b] += w
    if m:
        while True:
            best = None
            for a in sorted(groups):
                for b,w in sorted(adj[a].items()):
                    if b <= a:
                        continue
                    gain = w/m - strength[a]*strength[b]/(2*m*m)
                    if gain > 1e-12 and (best is None or gain > best[0]+1e-12):
                        best = (gain,a,b)
            if best is None:
                break
            _,a,b = best
            neighbors = (set(adj[a])|set(adj[b]))-{a,b}
            for c in sorted(neighbors):
                w = adj[a].get(c,0.)+adj[b].get(c,0.)
                adj[a][c] = adj[c][a] = w
                adj[c].pop(b,None)
            adj[a].pop(b,None)
            del adj[b]
            groups[a].update(groups.pop(b))
            strength[a] += strength[b]
            del strength[b]
    return sorted((tuple(sorted(group)) for group in groups.values()), key=lambda group:(-len(group),group))


def _witnesses(graph, internal, weights, representative, limit=3):
    """Pick diverse source pages, prioritizing representative links over peripheral ones.

    A chosen sentence is verbatim from a stored text chunk. All reported
    relations point to that same sentence; a 'co_mention' is never a fact.
    """
    candidates = {}
    for key,pair in internal.items():
        for edge,rows in pair['witnesses'].items():
            for row,sentence in rows.items():
                entry = candidates.setdefault((row,sentence), {'edges':set(),'strength':0.})
                entry['edges'].add(edge)
                entry['strength'] = max(entry['strength'],weights[key])
    selected = []
    used_pages,used_docs,covered = set(),set(),set()
    for _ in range(limit):
        ranked = []
        for (row,sentence),entry in candidates.items():
            d,p,_ = graph.idx.rows[row]
            if (d,p) in used_pages:
                continue
            terms = {j for a,b,_ in entry['edges'] for j in (a,b)}
            explicit = any(edge[2] != core.CO for edge in entry['edges'])
            # Prefer clean useful excerpts and varied sources. No fabricated text.
            quality = min(core.r.reference_penalty(graph.idx.rows[row][2]),
                          core.r.reference_penalty(sentence))
            score = (len((terms & representative)-covered),int(d not in used_docs),
                     len(terms & representative),quality,
                     int(40<=len(sentence)<=450),min(len(terms-covered),6),
                     int(explicit),entry['strength'],-len(sentence),-row)
            ranked.append((score,row,sentence,entry,terms))
        if not ranked:
            break
        _,row,sentence,entry,terms = max(ranked,key=lambda item:item[0])
        d,p,_ = graph.idx.rows[row]
        used_pages.add((d,p));used_docs.add(d);covered.update(terms)
        ordered = sorted(entry['edges'],key=lambda edge:(edge[2]==core.CO,edge))
        selected.append({'source':graph.source(row,sentence),
                         'terms':[ont.name(j) for j in sorted(terms)],
                         'relations':[{'subject':ont.name(a),'relation':label,'object':ont.name(b),
                                       'candidate':label!=core.CO}
                                      for a,b,label in ordered[:5]]})
    return selected


def _report(graph, group, node_pages, weights, pairs, scope):
    members = set(group)
    internal = {key:pair for key,pair in pairs.items() if set(key)<=members}
    strength = Counter()
    for (a,b) in internal:
        strength[a] += weights[a,b]; strength[b] += weights[a,b]
    # Internal weighted strength selects representative terms. De-emphasize
    # very generic graph hubs when forming a short display title.
    order = sorted(group,key=lambda j:(-strength[j]*(.6 if ont.name(j) in core.BROAD else 1.),j))
    representative = order[:3]
    pages = set().union(*(pair['pages'] for pair in internal.values()))
    explicit_count = sum(edge[2]!=core.CO for pair in internal.values() for edge in pair['witnesses'])
    types = Counter(ont.entity_type(j) for j in group)
    top_pairs = sorted(internal,key=lambda key:(-weights[key],key))[:3]
    links = [{'from':ont.name(a),'to':ont.name(b),'pages':len(internal[a,b]['pages']),
              'explicit_pages':len(internal[a,b]['explicit_pages'])}
             for a,b in top_pairs]
    title = ' / '.join(ont.name(j) for j in representative)
    assoc = '；'.join(f"{link['from']} ↔ {link['to']}（{link['pages']} 页）" for link in links)
    summary = '较强图谱关联：'+assoc+'。' if assoc else '该组暂无可归纳的图谱关联。'
    ident = sha256((VERSION+'|'+scope+'|'+','.join(map(str,group))).encode('utf8')).hexdigest()[:12]
    return {'id':ident,'title':title,'summary':summary,
            'members':[{'id':ont.name(j),'type':ont.entity_type(j),'pages':len(node_pages[j])} for j in order],
            'entity_types':dict(types),'entity_count':len(group),'pair_count':len(internal),
            'explicit_count':explicit_count,'pages':len(pages),'documents':len({d for d,_ in pages}),
            'links':links,'evidence':_witnesses(graph,internal,weights,set(representative))}


def build(graph, kind='全部'):
    """Build read-only scoped reports; singleton/unlinked terms stay ungrouped."""
    node_pages,weights,pairs = projection(graph,kind)
    groups = partition(node_pages,weights)
    reports = [_report(graph,group,node_pages,weights,pairs,kind) for group in groups if len(group)>=2]
    singletons = [ont.name(group[0]) for group in groups if len(group)==1]
    return {'version':VERSION,'source_graph_version':graph.version,'scope':kind,
            'library_sha256':core.r.checksum(graph.idx),
            'algorithm':'weighted-greedy-modularity','modularity':round(modularity(groups,weights),6),
            'node_count':len(node_pages),'pair_count':len(weights),
            'community_count':len(reports),'assigned_count':sum(x['entity_count'] for x in reports),
            'ungrouped':singletons,'communities':reports,
            'limitations':'本地加权模块度聚类；原句抽取式摘要。术语共现不是因果或事实证明，主题划分与规则图谱、文献范围有关。'}


def report(kind='全部', idx=None):
    """Cache by graph identity and scope; ingest swaps the corpus index."""
    global _CACHE_GRAPH
    graph = core.engine(idx)
    with LOCK:
        if _CACHE_GRAPH is not graph:
            _CACHE.clear()
            _CACHE_GRAPH = graph
        if kind not in _CACHE:
            _CACHE[kind] = build(graph,kind)
        return _CACHE[kind]
