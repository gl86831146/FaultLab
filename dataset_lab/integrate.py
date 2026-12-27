from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(n):return (HERE/n).read_text('utf-8-sig')
def inject(s):
    a=s.index('<nav>');b=s.index('</nav>',a);nav=s[a:b]
    anchor='<a href="#signalview">'
    assert nav.count(anchor)==1
    s=s[:a]+nav.replace(anchor,'<a href="#datasets">数据集管理</a>'+anchor)+s[b:]
    for src,dst in [
        ('const paths={',"const paths={datasets:'M4 6c0-2 16-2 16 0v12c0 2-16 2-16 0zM4 6c0 2 16 2 16 0M4 12c0 2 16 2 16 0',"),
        ('</style>',read('style.css')+'\n</style>'),
        ('</main>',read('page.html')+'\n</main>'),
        ('window.onhashchange=navigate;',read('page.js')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(src)==1,src
        s=s.replace(src,dst,1)
    return s
