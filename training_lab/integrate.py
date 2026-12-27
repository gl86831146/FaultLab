from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(n):return (HERE/n).read_text('utf-8-sig')
def inject(s):
    a=s.index('<nav>');b=s.index('</nav>',a);nav=s[a:b]
    anchor='<a href="#experiment">'
    assert nav.count(anchor)==1
    s=s[:a]+nav.replace(anchor,'<a href="#training">模型训练</a>'+anchor)+s[b:]
    for src,dst in [
        ('const paths={',"const paths={training:'M4 19h16M6 16v-4M10 16V8M14 16v-6M18 16V4M4 5l4-2',"),
        ('</style>',read('style.css')+'\n</style>'),
        ('</main>',read('page.html')+'\n</main>'),
        ('window.onhashchange=navigate;',read('page.js')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(src)==1,src
        s=s.replace(src,dst,1)
    return s
