"""Read-only real-data verification after the original local service is restarted."""
import json,urllib.request,uuid
from pathlib import Path
BASE='http://127.0.0.1:8766'
def get(path):
    return json.load(urllib.request.urlopen(BASE+path,timeout=40))
def post(path,**fields):
    boundary=uuid.uuid4().hex
    payload=''.join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k,v in fields.items())+f'--{boundary}--\r\n'
    req=urllib.request.Request(BASE+path,data=payload.encode(),headers={'X-Local':'1','Content-Type':'multipart/form-data; boundary='+boundary})
    return json.load(urllib.request.urlopen(req,timeout=60))
def main():
    root=Path(__file__).resolve().parent.parent
    html=urllib.request.urlopen(BASE+'/',timeout=10).read()
    assert html==(root/'index.html').read_bytes()
    assert b'id="signalview"' in html
    paths=get('/openapi.json')['paths']
    assert {'/ask','/detect','/experiment/builtin','/signal/catalog','/signal/analyze','/signal/frequencies'}<=set(paths)
    cat=get('/signal/catalog')
    assert not cat['warning'],cat['warning']
    cwru=[s for s in cat['sources'] if s['kind']=='bearing']
    marine=[s for s in cat['sources'] if s['kind']=='diesel']
    assert len(cwru)==16 and len(marine)==15,(len(cwru),len(marine))
    for s in cwru:
        r=post('/signal/analyze',source=s['id'],channel='DE',count=4096,vmd=str(s['id']=='cwru-105').lower())
        assert r['count']==4096 and r['fs']==12000 and len(r['fft']['x'])==2049
        print(s['label'],'RMS',r['stats'][1][1])
    for s in marine:
        # Check a numeric process channel from each real record; pick a plausible sensor, not a date field.
        channels=[c for c in s['channels'] if c['unit'].lower() not in ('','date','time','-','s','text')]
        if not channels:raise RuntimeError('No suitable process channel: '+s['label'])
        errors=[]
        for c in channels:
            try:r=post('/signal/analyze',source=s['id'],channel=c['id'],count=4096)
            except urllib.error.HTTPError as e:errors.append(e.read().decode());continue
            assert r['timed'] and r['fs'] is None and 'fft' not in r
            print(s['label'],c['label'],'time intervals',r['interval']);break
        else:raise RuntimeError(str(errors))
    print('All 31 real data records and original API route checks passed.')
if __name__=='__main__':main()
