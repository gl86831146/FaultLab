"""Local deterministic intent routing. Always use the caller's corpus snapshot."""
import re
from . import community, core, ontology as ont, search_modes
from rag_lab import rerank

VERSION = 'intent-router-v1'
FILES = ('graph_lab/auto.py','graph_lab/core.py','graph_lab/ontology.py',
         'graph_lab/community.py','graph_lab/search_modes.py','rag_lab/rerank.py','knowledge.py')
LABELS = {'fusion':'多路融合','graph-local':'局部搜索','graph-global':'全局搜索'}
OVERVIEW = re.compile(r'综述|概览|概述|总结|梳理|研究现状|研究进展|研究方向|有哪些|哪些方法|常用方法|技术路线|跨主题|overview|survey|summari[sz]e|state of the art|what methods',re.I)
EXACT = re.compile(r'原文|原句|页码|第\s*\d+\s*页|精确匹配|逐字|exact quote|page number|[“"][^”"]+[”"]',re.I)
LINK = re.compile(r'区分|区别|对比|比较|影响|联系|关联|关系|机理|原因|怎么|如何|为什么|how |why |compare|difference|relationship',re.I)

def choose(question, retry=False):
    question=question.strip()[:500]
    entities=list(dict.fromkeys(ont.name(j) for _,_,j in core.mentions(question)[1]))
    specific=[x for x in entities if x not in core.BROAD]
    if retry:
        method,reason='fusion','独立来源不足，改用领域扩展词做多路融合补查'
    elif EXACT.search(question):
        method,reason='fusion','问题要求定位原文或页码，优先匹配关键词'
    elif OVERVIEW.search(question) and (entities or '故障' in question):
        method,reason='graph-global','问题涉及综述或多种方法，跨相关主题选择证据'
    elif specific or (entities and LINK.search(question)):
        method,reason='graph-local','围绕具体实体或关系查找原文'
    else:
        method,reason='fusion','缺少明确的图谱检索意图，采用多路融合'
    return dict(version=VERSION,selected=method,reason=reason,entities=entities[:8])

def run(query,kind='全部',idx=None,*,intent=None,retry=False):
    if kind not in community.SCOPES:
        raise ValueError('请选择有效文献范围。')
    idx=idx if idx is not None else core.r.kb.index
    decision=choose(query if intent is None else intent,retry)
    selected=decision['selected']
    fn={'fusion':rerank.search,'graph-local':search_modes.search_local,
        'graph-global':search_modes.search_global}[selected]
    hits=fn(query[:500],kind,idx) if query.strip() else []
    expanded=sum(h.get('graph_origin') in ('community','graph') for h in hits)
    actual=selected if expanded or selected=='fusion' else 'fusion'
    reason=decision['reason']
    if not hits:
        actual='none'
        reason+='。当前范围没有匹配证据'
    elif actual!=selected:
        reason+='。无可用扩展，保留融合结果'
    decision.update(actual=actual,label=LABELS.get(actual,'无匹配'),reason=reason,
                    selected_label=LABELS[selected],expanded=expanded,count=len(hits))
    return [dict(h,auto_route=decision) for h in hits],decision

def search(q,kind='全部',idx=None):
    return run(q,kind,idx)[0]
