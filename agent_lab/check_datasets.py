from pathlib import Path
import json, urllib.request as u,urllib.parse as p
def sample(key):
 req=u.Request('http://127.0.0.1:8766/agent/run',data=p.urlencode(dict(demo=key)).encode(),headers={'X-Local':'1'})
 return json.load(u.urlopen(req,timeout=40))
total=0
for hp in range(4):
 for code in [97,105,118,130]:
  r=sample('cwru-'+str(code+hp))
  c=r['comparison']
  assert r['device']=='轴承' and f'{hp} HP' in r['split']
  assert c['rows'][0][2]==sum(row[1] for row in r['rows'])
  assert c['rows'][1][2]==sum(row[2] for row in r['rows'])
  total+=c['rows'][0][2]
assert total==915
print('16 CWRU records checked',total,flush=True)
metrics=json.loads(Path('diesel_lab/metrics.json').read_text('utf8'))
for i,m in enumerate(metrics['rows']):
 r=sample(f'marine-{i}')
 c=r['comparison']
 assert c['label']==m['name'] and m['file'] in r['source']
 assert c['rows'][0][1:]==[m['tn'],m['fp']] and c['rows'][1][1:]==[m['fn'],m['tp']],i
print('15 marine trials match previous evaluation')
