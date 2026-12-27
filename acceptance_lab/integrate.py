"""Inject the acceptance demonstration panel into the existing workbench."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    manifest=HERE/'result.json'
    if not manifest.is_file():return s
    data=json.loads(manifest.read_text('utf8'))
    assert data['schema']==1 and {x['kind'] for x in data['samples']}=={'bearing','diesel'}
    html=(HERE/'panel.html').read_text('utf8')
    css=(HERE/'panel.css').read_text('utf8')
    js=(HERE/'panel.js').read_text('utf8').replace('ACCEPTANCE_SNAPSHOT',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))
    for a,b in [('<div id="wb-counts" class="wb-counts"></div>','<div id="wb-counts" class="wb-counts"></div>'+html),('</style>',css+'\n</style>'),('window.onhashchange=navigate;',js+'\nwindow.onhashchange=navigate;')]:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    return s

