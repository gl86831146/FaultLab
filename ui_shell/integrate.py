"""Final composition of the original FaultLab interface, preserving all module routes."""
from pathlib import Path
from html import escape
import re

HERE=Path(__file__).resolve().parent
GROUPS=(
    ('智能科研',('workbench','chat','workflow','casework','agent')),
    ('数据与诊断',('datasets','signalview','detect','training','experiment','marine')),
    ('文献知识库',('kb','papers','graphview')),
    ('科研成果',('researchcenter','researchreport','reports')),
    ('质量评估',('rageval','answereval')),
    ('系统管理',('history','settings','maintenance','releaseguide')),
)

def inject(s):
    # Legacy shell and chat styles used an unqualified header selector, which
    # also fixed semantic headers in the RAG, answer and case pages.
    start=s.index('<style>')+len('<style>');end=s.index('</style>',start)
    css=s[start:end]
    css=re.sub(r'(?<![\w#.-])header\b','#appSidebar',css)
    s=s[:start]+css+'\n'+(HERE/'style.css').read_text('utf8')+'\n'+s[end:]
    start=s.index('<nav>');end=s.index('</nav>',start)
    old=s[start+len('<nav>'):end]
    src=re.findall(r'<a href="#([a-z]+)">([^<]+)</a>',old)
    links=dict(src);expected=[k for _,ks in GROUPS for k in ks]
    # Fail instead of silently removing any existing entry if another module is installed.
    assert len(src)==len(expected) and set(links)==set(expected),('navigation mismatch',src,expected)
    chunks=[]
    for i,(name,keys) in enumerate(GROUPS):
        rows=''.join(f'<a href="#{k}">{escape(links[k])}</a>' for k in keys)
        chunks.append(f'<details class="fl-navgroup" data-group="{escape(name)}"'+(' open' if i==0 else '')+f'><summary>{escape(name)}<span aria-hidden="true"></span></summary><div class="fl-navlinks">{rows}</div></details>')
    s=s[:start]+'<nav id="flNav" aria-label="FaultLab 功能导航">'+''.join(chunks)+s[end:]
    anchor='<button id="new"><i data-icon="plus"></i>新建对话</button>'
    assert s.count(anchor)==1
    toggle='<button id="flNavToggle" type="button" aria-controls="flNav" aria-expanded="false"><i data-icon="menu"></i><span>菜单</span></button>'
    s=s.replace(anchor,anchor+toggle,1)
    s=s.replace('</nav><div id="recent"></div>','</nav><details id="flRecent" hidden><summary>最近对话<span aria-hidden="true"></span></summary><div id="recent"></div></details>',1)
    s=s.replace('</header><main>','</header><button type="button" id="flNavBackdrop" aria-label="关闭功能菜单" hidden></button><main>',1)
    old='<main><div class="row"><h1 id="heading">智能问答</h1><span class="end" id="model"></span></div>'
    new='<main><div class="row fl-pagebar"><div class="fl-pagetitle"><span id="flCrumb"></span><h1 id="heading" tabindex="-1">智能问答</h1></div><span class="end" id="model"></span></div>'
    assert s.count(old)==1
    s=s.replace(old,new,1)
    s=s.replace('const paths={',"const paths={menu:'M4 6h16M4 12h16M4 18h16',experiment:'M4 19h16M7 16v-6M12 16V5M17 16v-9',marine:'M3 7h17v10H3zM7 7V4h8v3M7 12h10M7 17v3M16 17v3',reports:'M5 3h10l4 4v14H5zM8 11h8M8 15h8M8 18h5',",1)
    s=s.replace("const links=[...document.querySelectorAll('nav a')]","const links=[...document.querySelectorAll('#flNav a')]",1)
    s=s.replace("const current=links.find(a=>a.hash===location.hash)||links[0]","const current=links.find(a=>a.hash===location.hash)||links[0];if(location.hash!==current.hash)location.replace(current.hash)",1)
    anchor='window.onhashchange=navigate;'
    assert s.count(anchor)==1
    s=s.replace(anchor,(HERE/'navigation.js').read_text('utf8')+'\n'+anchor,1)
    anchor="links.forEach(a=>{a.classList.toggle('active',a===current);$(a.hash.slice(1)).hidden=a!==current})"
    assert s.count(anchor)==1
    s=s.replace(anchor,anchor+'\n flCurrentPage(current);',1)
    return s



