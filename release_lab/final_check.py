"""First-version read-only live smoke check. Never calls DeepSeek or trains a model."""
import json,io,urllib.request,urllib.parse,re
from pathlib import Path
from html.parser import HTMLParser
from collections import Counter
from datetime import datetime,timezone
from zipfile import ZipFile
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:8766'
def get(path,method='GET'):
    with urllib.request.urlopen(urllib.request.Request(BASE+path,headers={'X-Local':'1'},method=method),timeout=45) as r:
        return r.read()
def j(path,method='GET'):return json.loads(get(path,method))
class Parse(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.routes=[];self.in_nav=False
    def handle_starttag(self,t,a):
        a=dict(a)
        if 'id' in a:self.ids.append(a['id'])
        if t=='nav' and a.get('id')=='flNav':self.in_nav=True
        if self.in_nav and t=='a' and a.get('href','').startswith('#'):self.routes.append(a['href'][1:])
    def handle_endtag(self,t):
        if t=='nav':self.in_nav=False
def main():
    out={'checked_at':datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),'version':'1.0','checks':{}}
    checks=out['checks']
    html=get('/').decode('utf8');p=Parse();p.feed(html)
    assert not [k for k,v in Counter(p.ids).items() if v>1] and all(r in p.ids for r in p.routes)
    assert len(p.routes)==len(set(p.routes))>=22
    checks['navigation']={'pages':len(p.routes),'unique_ids':len(p.ids)}
    library=j('/library');data=j('/dataset-lab/catalog');signal=j('/signal/catalog')
    assert len(library['files'])>0 and library['chunks']>0
    assert len(data['records'])>=31 and len(signal['sources'])>=31 and not signal['warning']
    checks['data_library']={'documents':len(library['files']),'chunks':library['chunks'],'public_sources':len(signal['sources']),'dataset_records':len(data['records'])}
    for q,kind in [('轴承 内圈 包络谱','轴承'),('柴油机 微弱故障 多变量统计','柴油机')]:
        rows=j('/search?'+urllib.parse.urlencode({'q':q,'kind':kind}))
        assert rows and all(x['text'] and x['page']>0 for x in rows)
    checks['local_search']='passed'
    tr=j('/training-lab/history')['runs'];runs=j('/workflow/history')['runs'];cases=j('/case-lab/history')['cases']
    projects=j('/research-center/projects')['projects'];inv=j('/research-center/inventory')
    assert not inv['warnings'];j('/training-lab/options')
    before=[len(tr),len(runs),len(cases),len(projects)]
    checks['archives']={'models':len(tr),'experiments':len(runs),'cases':len(cases),'projects':len(projects),'inventory':len(inv['nodes'])}
    a=json.loads((ROOT/'acceptance_lab/result.json').read_text('utf8'))
    for v in a['samples']:
        src=j('/dataset-lab/detail/'+v['source']+('?channel=4' if v['kind']=='diesel' else ''))
        assert src['record']['id']==v['source'] and src['preview']['rows']>0
        assert v['model_id'] in {m['id'] for m in j('/workflow/models?source='+v['source'])['models']}
        c=j('/case-lab/case/'+v['case_id']);assert c['source_current'] and c['model']['id']==v['model_id']
        turn=next(t for t in c['turns'] if t['run_id']==v['run_id'])
        assert turn['state']=='completed' and len(turn['steps'])==3 and all(s['evidence']['verification']=='verified' for s in turn['steps'])
        report=j('/report-lab/run/'+v['run_id'])
        assert report['replay']=='verified' and report['figures']==v['report']['figures'] and v['run_id'] in report['html']
        checks[v['kind']]={'source':v['source'],'tools':3,'figures':report['figures'],'model':v['model_name'],'metrics':v['result']}
    detail=j('/research-center/project/'+a['project_id']);assert not detail['broken']
    with ZipFile(io.BytesIO(get('/research-center/project/'+a['project_id']+'/export'))) as z:
        assert z.testzip() is None
        hashes=json.loads(z.read('sha256_manifest.json'))
        assert all(sha256(z.read(k)).hexdigest()==v for k,v in hashes.items())
    checks['project_export']='passed'
    rag=j('/rag-eval/status');evaluations=j('/rag-eval/history')['runs'];answer=j('/answer-eval/status');ae=j('/answer-eval/history')['runs']
    checks['rag']={'active':rag['active'],'evaluations':len(evaluations)}
    checks['answer']={'key_configured':answer['key_configured'],'offline':answer['offline'],'archived_evaluations':len(ae),'generated':sum(x['metrics']['generated'] for x in ae),'fresh_remote_call':False}
    audit=j('/maintenance/audit');assert audit['healthy']
    backups=j('/maintenance/status')['backups'];assert backups
    b=next(x for x in backups if x['public_data']);v=j('/maintenance/backup/'+b['id']+'/verify','POST')
    assert v['verified']
    checks['maintenance']={'public_files':audit['public_files'],'public_total':audit['public_total'],'backup_id':b['id'],'backup_files':b['files'],'backup_bytes':b['bytes'],'issues':len(audit['issues'])}
    after=[len(j('/training-lab/history')['runs']),len(j('/workflow/history')['runs']),len(j('/case-lab/history')['cases']),len(j('/research-center/projects')['projects'])]
    assert before==after
    out['no_archive_writes']=True;out['no_external_calls']=True
    target=ROOT/'release_lab/final_check.json';target.write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(out,ensure_ascii=True))
if __name__=='__main__':main()

