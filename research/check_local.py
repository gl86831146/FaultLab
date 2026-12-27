"""Read-only test on the original machine. Does not contact an external model."""
import json,urllib.request as http
from pathlib import Path
root=Path(__file__).resolve().parent.parent
url='http://127.0.0.1:8766'
html=http.urlopen(url,timeout=8).read()
assert html==(root/'index.html').read_bytes()
assert all(x.encode() in html for x in ('正常与故障四分类','柴油机实验','轴承四分类 · 模型对比'))
schema=json.load(http.urlopen(url+'/openapi.json',timeout=8))
assert {'/ask','/detect','/experiment/builtin'}<=set(schema['paths'])
d=json.loads((root/'diesel_lab/metrics.json').read_text('utf-8-sig'))
assert len(d['rows'])==15
for m in [d,*d.get('comparison',[])]:
 a=m['total']
 assert all(sum(r[k] for r in m['rows'])==v for k,v in a.items())
 print(len(m['rows']),sum(a.values()),'recall',a['tp']/(a['tp']+a['fn']),'FPR',a['fp']/(a['fp']+a['tn']))
