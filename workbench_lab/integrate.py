from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    anchor='<a href="#chat">智能问答</a>'
    assert s.count(anchor)==1
    s=s.replace(anchor,'<a href="#workbench">科研工作台</a>'+anchor,1)
    for a,b in [('const paths={',"const paths={workbench:'M3 4h18v16H3zM3 9h18M9 9v11M13 13h5M13 16h4',"),('</style>',(HERE/'style.css').read_text('utf8')+'\n</style>'),('</main>',(HERE/'page.html').read_text('utf8')+'\n</main>'),('window.onhashchange=navigate;',(HERE/'page.js').read_text('utf8')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    return s
