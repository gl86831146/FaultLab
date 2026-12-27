from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(n):return (HERE/n).read_text('utf-8-sig')
def inject(s):
    a=s.index('<nav>');b=s.index('</nav>',a);nav=s[a:b];anchor='<a href="#rageval">'
    assert nav.count(anchor)==1
    s=s[:a]+nav.replace(anchor,'<a href="#answereval">回答评估</a>'+anchor,1)+s[b:]
    for src,dst in [
       ('const paths={',"const paths={answereval:'M4 3h16v14H9l-5 4zM8 10l3 3 5-6',"),
       ('</style>',read('style.css')+'\n</style>'),
       ('</main>',read('page.html')+'\n</main>'),
       ('window.onhashchange=navigate;',read('page.js')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(src)==1,src
        s=s.replace(src,dst,1)
    return s
