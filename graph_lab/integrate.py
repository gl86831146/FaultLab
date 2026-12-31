"""Add a graph-assisted retrieval option without changing the old default."""
from pathlib import Path
HERE=Path(__file__).resolve().parent

def inject(s):
    def put(a,b):
        nonlocal s
        assert s.count(a)==1,(a,s.count(a))
        s=s.replace(a,b,1)
    # Keep old hidden checkboxes for compatible programmatic callers.
    for prefix in ('chat','kb'):
        start=s.rfind('<label>',0,s.index(f'id="{prefix}-fusion"'))
        end=s.index('</label>',start)+len('</label>')
        s=s[:start]+f'<input id="{prefix}-fusion" type="checkbox" hidden><label class="kg-mode">检索方式 <select id="{prefix}-retrieval" aria-label="检索方式"><option value="active">默认检索</option><option value="auto">Agent 自动选择</option><option value="fusion">多路融合</option><option value="graph">GraphRAG 图谱检索</option><option value="graph-local">GraphRAG · 局部搜索</option><option value="graph-global">GraphRAG · 全局搜索</option></select></label>'+s[end:]
    put("$('kb-fusion').checked?'fusion':'active'","kgStrategy('kb')")
    put("$('chat-fusion').checked?'fusion':'active'","kgStrategy('chat')")
    put("$('chat-fusion').checked=$('kb-fusion').checked;","kgSetMode('chat',kgStrategy('kb'));")
    put('仅在本地检索。开启后优先扩大前五条的证据覆盖，弱匹配可能无结果。','本地检索不调用 API；图谱检索可沿论文术语关系扩展证据。')
    put('block.append(heading,tag,p,button(', 'block.append(heading,tag,p);if(h.graph_origin||h.auto_route)block.append(kgHit(h));block.append(button(')
    put(r"d.append(el('summary','','['+(i+1)+'] '+h.title+' · 第 '+h.page+' 页'),el('small','',h.name),el('p','',h.text.replace(/[\x00-\x1f]/g,' ')));body.append(d)",
        r"d.append(el('summary','','['+(i+1)+'] '+h.title+' · 第 '+h.page+' 页'),el('small','',h.name),el('p','',h.text.replace(/[\x00-\x1f]/g,' ')));if(h.graph_origin||h.auto_route)d.append(kgHit(h));body.append(d)")
    put("const actions=el('div','actions')","if(m.hits?.some(h=>h.graph_origin||h.auto_route))box.append(el('p','kg-response-note',kgResponseNote(m.hits)));const actions=el('div','actions')")
    s=s.replace('<a href="#graphview">文献关联图</a>','<a href="#graphview">知识图谱</a>')
    put('<section id="graphview" hidden>','<section id="graphview" hidden>'+(HERE/'panel.html').read_text('utf8')+'<details class="kg-legacy"><summary>原有术语与文献关联</summary>')
    put('<div id="pages"></div></section>','<div id="pages"></div></details></section>')
    put("if(current.hash==='#graphview')graph()","if(current.hash==='#graphview')kgExplore()")
    put('<aside class="rag-caution">',(HERE/'eval.html').read_text('utf8')+'<aside class="rag-caution">')
    put('</style>',(HERE/'style.css').read_text('utf8')+'</style>')
    put('window.onhashchange=navigate;', (HERE/'page.js').read_text('utf8')+'\nwindow.onhashchange=navigate;')
    return s
