import urllib.request as u, urllib.error, json,zipfile
from pathlib import Path
base='http://127.0.0.1:8766'
def send(data=None,name='run.csv',status=200,local=True,**fields):
    boundary='TestingMultipart345992'
    parts=[]
    for key,val in fields.items():
        parts.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n{val}'.encode())
    if data is not None:parts.append(f'Content-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+data)
    body=b''.join(b'--'+boundary.encode()+b'\r\n'+part+b'\r\n' for part in parts)+b'--'+boundary.encode()+b'--\r\n'
    headers={'Content-Type':'multipart/form-data; boundary='+boundary}
    if local:headers['X-Local']='1'
    try:r=u.urlopen(u.Request(base+'/agent/run',data=body,headers=headers),timeout=45)
    except urllib.error.HTTPError as e:r=e
    raw=r.read()
    assert r.status==status,(r.status,raw[:250])
    return json.loads(raw)
for kind in ['bearing','diesel']:
    sample=u.urlopen(base+'/agent/sample/'+kind).read()
    demo=send(demo=kind)
    upload=send(sample,fs=12000)
    assert upload['rows']==demo['rows'] and upload['hits'] and upload['title']==demo['title']
    print(kind,upload['title'],upload['split'],len(upload['hits']),flush=True)
    if kind=='bearing':
        assert send(sample,fs=1024,status=400)['detail']
        assert send(Path('cwru_lab/data/105.mat').read_bytes(),'105.mat')['rows']==demo['rows']
        assert send(Path('four/normal/99.mat').read_bytes(),'99.mat')['title'].endswith('正常')
    else:
        z=zipfile.ZipFile('diesel_lab/marine.zip')
        original=z.read(next(n for n in z.namelist() if n.endswith('AF_Clogging_40_Load.csv')))
        assert send(original)['rows']==demo['rows']
send(demo='diesel',local=False,status=403)
send(b'Engine Speed\n1500',status=400)
send(b'garbage','run.mat',status=400)
send(b'acceleration_g\n'+b'0\n'*2048,fs=12000,status=400)
print('agent HTTP checks OK')
