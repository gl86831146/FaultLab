import urllib.request as u, urllib.parse as p, json
from pathlib import Path
base='http://127.0.0.1:8766'
def get(route,**kw):
    return json.load(u.urlopen(base+route+'?'+p.urlencode(kw)))
a=get('/library')
print(a['chunks'],len(a['files']),a['ready'])
html=u.urlopen(base).read().decode()
assert all(x in html for x in ['智能问答','文献检索','新建对话','发送问题'])
for q in ['柴油机微弱故障','轴承内圈与外圈故障的包络谱','柴油机失火 XGBoost','轴承剩余寿命预测','动态增强','SDP-DenseNet','CWRU','变分模态分解','柴油机PHM','量子纠缠']:
    hits=get('/search',q=q)
    print(q,[(h['title'],h['page']) for h in hits[:2]])
assert all(x['kind']=='轴承' for x in get('/search',q='振动',kind='轴承'))
if not a['ready']:
    try:u.urlopen(u.Request(base+'/ask',data=b'q=CWRU',headers={'X-Local':'1'}))
    except u.HTTPError as e:assert e.code==400
    else:raise AssertionError()
assert json.load(u.urlopen(base+'/detect',data=b'kind=bearing&fs=1024'))['channels'][0]['count']==8
path=Path('private/vectors.npz')
stamp=path.stat().st_mtime_ns
import knowledge
assert stamp==path.stat().st_mtime_ns
print('OK')


