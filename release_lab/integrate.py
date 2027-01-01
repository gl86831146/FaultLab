"""Add the final guide and generate a standalone local handbook from the same source."""
from pathlib import Path
import re
HERE=Path(__file__).resolve().parent
def inject(s):
    anchor='<a href="#maintenance">系统维护</a>'
    assert s.count(anchor)==1
    guide=(HERE/'guide.html').read_text('utf-8-sig')
    css=(HERE/'guide.css').read_text('utf-8-sig')
    s=s.replace(anchor,anchor+'<a href="#releaseguide">使用手册</a>',1)
    for a,b in [('const paths={',"const paths={releaseguide:'M4 3h12l4 4v14H4zM8 10h8M8 14h8M8 18h6',"),('</main>',guide+'</main>'),('</style>',css+'</style>')]:
        assert s.count(a)==1,a
        s=s.replace(a,b,1)
    standalone=guide.replace('id="releaseguide" hidden','id="releaseguide"')
    standalone=re.sub(r'href="#([a-z]+)"',r'href="http://127.0.0.1:8766/#\1"',standalone)
    standalone='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>FaultLab V2.0 使用手册</title><style>*{box-sizing:border-box}body{background:#eef3f4;margin:0;font:15px/1.65 "Microsoft YaHei",sans-serif;color:#233f48}main{max-width:1050px;margin:auto;padding:24px}a{color:#08756f}@media print{body{background:white}.guide-card{break-inside:avoid}main{padding:8px}}'+css+'</style></head><body><main>'+standalone+'</main></body></html>'
    (HERE.parent/'docs').mkdir(exist_ok=True)
    (HERE.parent/'docs'/'FaultLab-使用手册.html').write_text(standalone,'utf8')
    return s

