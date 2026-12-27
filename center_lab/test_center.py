import unittest, tempfile, json, zipfile, io, shutil
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from center_lab import core,compare
from training_lab import store
class CenterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=core.ROOT/'private')
        self.old=core.DIR
        core.DIR=Path(self.tmp.name)/'projects'
        self.client=TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'})
        self.inv=self.client.get('/research-center/inventory').json()
        self.by={core.key(n['ref']):n for n in self.inv['nodes']}
    def tearDown(self):
        core.DIR=self.old
        self.tmp.cleanup()
    def test_inventory_and_links(self):
        self.assertGreaterEqual(len(self.inv['nodes']),41)
        self.assertEqual(self.inv['warnings'],[])
        case=next(n for n in self.inv['nodes'] if n['ref']['type']=='case')
        rr=self.client.get('/research-center/record/case/'+case['ref']['id'])
        self.assertEqual(rr.status_code,200,rr.text[:400])
        v=rr.json()['verification']
        self.assertEqual(v['verified_refs'],v['total_refs'])
        self.assertGreaterEqual(case['turn_count'],3)
        for n in self.inv['nodes']:
            for l in n['links']:
                self.assertEqual(l['state'],'linked')
        self.assertEqual(TestClient(app,base_url='http://127.0.0.1:8766').get('/research-center/inventory').status_code,403)
        self.assertEqual(self.client.get('/research-center/record/training/not-a-uuid').status_code,400)
    def test_project_and_export(self):
        r=self.client.post('/research-center/project',data={'title':'测试项目','question':'证据链','status':'active'})
        self.assertEqual(r.status_code,200,r.text)
        p=r.json();case=next(n['ref'] for n in self.inv['nodes'] if n['ref']['type']=='case')
        root='/research-center/project/'+p['id']
        data={'revision':p['revision'],'items_json':json.dumps([case])}
        r=self.client.post(root+'/members',data=data)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.post(root+'/members',data=data).status_code,409)
        d=self.client.get(root).json()
        self.assertGreater(len(d['nodes']),1)
        self.assertEqual(d['broken'],[])
        r=self.client.get(root+'/export')
        self.assertEqual(r.status_code,200,r.text[:300] if r.status_code!=200 else '')
        z=zipfile.ZipFile(io.BytesIO(r.content))
        m=json.loads(z.read('sha256_manifest.json'))
        for name,h in m.items():self.assertEqual(sha256(z.read(name)).hexdigest(),h)
        self.assertFalse(any(n.endswith(('.joblib','.mat','.env')) for n in z.namelist()))
        self.assertEqual(json.loads(z.read('export_status.json'))['record_errors'],[])
        rev=d['project']['revision']
        e=self.client.post(root+'/edit',data={'revision':rev,'title':'修改名称','question':'研究问题','status':'planned'})
        self.assertEqual(e.status_code,200,e.text)
        self.assertEqual(e.json()['title'],'修改名称')
        self.assertEqual(self.client.post(root+'/members',data={'revision':e.json()['revision'],'items_json':'[]'}).status_code,200)
        self.assertEqual(self.client.get(root).json()['nodes'],[])
        self.assertEqual(self.client.get('/research-center/record/case/'+case['id']).status_code,200)
    def test_compare_real_and_paired(self):
        models=[n for n in self.inv['nodes'] if n['ref']['type']=='training' and n['domain']=='bearing']
        ids=[n['ref']['id'] for n in models[:2]]
        result=self.client.get('/research-center/compare',params={'ids':','.join(ids)}).json()
        self.assertEqual(len(result['rows']),2)
        self.assertFalse(result['pairs'][0]['comparable'])
        self.assertTrue(any('独立测试' in x for x in result['pairs'][0]['reasons']))
        original=store.DIR
        with tempfile.TemporaryDirectory(dir=core.ROOT/'private') as t:
            folder=Path(t)
            a=ids[0];b=str(uuid4())
            for id in (a,b):
                for suffix in ('.joblib','.csv'):shutil.copyfile(original/(a+suffix),folder/(id+suffix))
                r=json.loads((original/(a+'.json')).read_text('utf8'));r['id']=id
                (folder/(id+'.json')).write_text(json.dumps(r,ensure_ascii=False),'utf8')
            with patch.object(store,'DIR',folder):
                same=compare.compare([a,b]);self.assertTrue(same['pairs'][0]['comparable'])
                self.assertEqual(same['pairs'][0]['paired']['n'],same['rows'][0]['metrics']['support'])
                with (folder/(b+'.csv')).open('a') as f:f.write('tamper')
                bad=compare.compare([a,b]);self.assertFalse(bad['pairs'][0]['comparable']);self.assertEqual(len(bad['errors']),1)
if __name__=='__main__':unittest.main()

