from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(name):return (HERE/name).read_text('utf-8-sig')
def inject(s):
    if 'id="workflow"' in s:return s
    a=s.index('<nav>');b=s.index('</nav>',a)
    nav=s[a:b];anchor='<a href="#agent">'
    assert nav.count(anchor)==1
    s=s[:a]+nav.replace(anchor,'<a href="#workflow">\u79d1\u7814 Agent</a>'+anchor,1)+s[b:]
    pairs=[
        ('const paths={',"const paths={workflow:'M4 5h6v5H4zM14 14h6v5h-6zM7 10v7h7M17 14V7h-7',"),
        ('</style>',read('style.css')+'\n</style>'),
        ('</main>',read('page.html')+'\n</main>'),
        ('window.onhashchange=navigate;',read('planner.js')+'\n'+read('panel.js')+'\nwindow.onhashchange=navigate;')]
    for src,dst in pairs:
        assert s.count(src)==1,src
        s=s.replace(src,dst,1)
    return s
