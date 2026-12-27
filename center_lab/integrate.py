from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    anchor='<a href="#researchreport">科研报告</a>'
    assert s.count(anchor)==1
    s=s.replace(anchor,'<a href="#researchcenter">科研实验管理</a>'+anchor,1)
    for a,b in [('const paths={',"const paths={researchcenter:'M3 7h7l2 2h9v12H3zM7 13h10M7 17h6',"),('</style>',(HERE/'style.css').read_text('utf8')+'\n</style>'),('</main>',(HERE/'page.html').read_text('utf8')+'\n</main>'),('window.onhashchange=navigate;',(HERE/'page.js').read_text('utf8')+'\nwindow.onhashchange=navigate;')]:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    return s
