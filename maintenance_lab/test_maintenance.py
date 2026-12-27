"""Local maintenance regression checks; no modifications to real research archives."""
import json,io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile,ZIP_DEFLATED
from fastapi.testclient import TestClient
from app import app
from maintenance_lab import core
from maintenance_lab.router import LOCK
from workflow_lab import router as w
from uuid import uuid4

def req(c,method,path,status=200,**kw):
    r=c.request(method,path,**kw);assert r.status_code==status,(path,r.status_code,r.text[:200]);return r
def test():
    with TemporaryDirectory(dir=w.ROOT/'private') as t:
        base=Path(t).resolve();root=base/'src';dest=base/'restore';backups=base/'backups'
        doc=root/'private/doc0.json';doc.parent.mkdir(parents=True);doc.write_text(json.dumps({'name':'fixture','pages':['evidence']}),'utf8')
        (root/'.env').write_text('FAKE_KEY=EXCLUDED','utf8')
        (root/'private/log.txt').write_text('exclude','utf8')
        for name in core.PUBLIC:
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture raw file')
        with patch.object(core,'ROOT',root),patch.object(core,'DIR',backups):
            c=TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'})
            assert TestClient(app,base_url='http://127.0.0.1:8766').get('/maintenance/status').status_code==403
            req(c,'GET','/maintenance/audit')
            with LOCK:req(c,'POST','/maintenance/backup',409,data={'include_public':'true'})
            created=req(c,'POST','/maintenance/backup',data={'include_public':'true'}).json()
            assert created['verified'] and created['files']==18
            id=created['id'];p=core.backup_path(id,backups);m=core.verify(p)
            assert not any('.env' in v['path'] or 'log' in v['path'] for v in m['files'])
            assert req(c,'POST','/maintenance/backup/'+id+'/verify').json()['verified']
            assert req(c,'GET','/maintenance/backup/'+id+'/download').content==p.read_bytes()
            listed=req(c,'GET','/maintenance/status').json();assert listed['backups'][0]['id']==id
            assert len(core.restore_preview(p,dest)['missing'])==18
            assert core.restore_missing(p,dest)['restored']==18
            assert not core.restore_preview(p,dest)['missing']
            assert core.restore_missing(p,dest)['restored']==0
            (dest/'private/doc0.json').write_text('newer data','utf8')
            conflict=core.restore_preview(p,dest);assert conflict['conflicts']==['private/doc0.json']
            try:core.restore_missing(p,dest);raise AssertionError('conflicting file overwritten')
            except ValueError:pass
            assert (dest/'private/doc0.json').read_text('utf8')=='newer data'
            assert not (dest/'.env').exists()
            # Rewrite same size payload to emulate a corrupted-but-readable ZIP.
            corrupt=base/'corrupt.zip'
            with ZipFile(p) as src,ZipFile(corrupt,'w',ZIP_DEFLATED) as z:
                for name in src.namelist():
                    b=src.read(name)
                    if name=='files/private/doc0.json':b=b'X'+b[1:]
                    z.writestr(name,b)
            try:core.verify(corrupt);raise AssertionError('corruption accepted')
            except ValueError:pass
            # Extra unlisted entry and traversal attempt are both rejected.
            malicious=base/'malicious.zip'
            with ZipFile(p) as src,ZipFile(malicious,'w') as z:
                for name in src.namelist():z.writestr(name,src.read(name))
                z.writestr('files/../.env','bad')
            try:core.verify(malicious);raise AssertionError('unexpected archive entry accepted')
            except ValueError:pass
            assert not core.allowed('private/../../.env') and not core.allowed('private/.env')
            req(c,'POST','/maintenance/backup/not-a-uuid/verify',400)
    print('PASS: local guard, busy guard, full backup/hash/download, isolated restore, no overwrite, no secrets, corruption, unsafe paths.')
if __name__=='__main__':test()

