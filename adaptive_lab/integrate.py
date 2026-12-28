from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    pairs=[('<div id="wb-counts" class="wb-counts"></div>',(HERE/'panel.html').read_text('utf8')+'\n<div id="wb-counts" class="wb-counts"></div>'),
           ('<div class="wf-layout">','<a class="ad-link" href="#workbench">打开自主研究 Agent（V2.0）</a><div class="wf-layout">'),
           ('</style>',(HERE/'style.css').read_text('utf8')+'\n</style>'),
           ('window.onhashchange=navigate;',(HERE/'panel.js').read_text('utf8').replace('/* insights */',(HERE/'insights.js').read_text('utf8')).replace('/* dialog */',(HERE/'dialog.js').read_text('utf8'))+'\nwindow.onhashchange=navigate;')]
    for a,b in pairs:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    return s
