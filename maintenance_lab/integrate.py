from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    anchor='<a href="#settings">模型与服务</a>'
    assert s.count(anchor)==1
    s=s.replace(anchor,anchor+'<a href="#maintenance">系统维护</a>',1)
    for a,b in [('const paths={',"const paths={maintenance:'M3 6h18v14H3zM3 6l3-3h12l3 3M8 11h8M12 8v8',"),('</main>',(HERE/'page.html').read_text('utf-8-sig')+'</main>'),('</style>',(HERE/'style.css').read_text('utf-8-sig')+'</style>'),('window.onhashchange=navigate;',(HERE/'page.js').read_text('utf-8-sig')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    return s

