"""Reproducible first-stage acceptance on actual public data and saved models.
Default: isolated. --publish: create only clearly named, verified demo records.
"""
import argparse,csv,io,json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from fastapi.testclient import TestClient
from app import app
from case_lab import core as cases
from center_lab import core as center
from report_lab.evidence import summaries,replay_signal
from workflow_lab import router as w

HERE=Path(__file__).resolve().parent
MARKER=HERE/'result.json'
TITLE='第一版验收示例 · 轴承与柴油机'
SAMPLES=[
 dict(kind='bearing',name='轴承',source='cwru-106',channel='DE',model='194aa4b9-1999-47b8-a55f-58b2928fabca',figures=6,question='验收示例：分析轴承驱动端振动、独立留出模型预测和相关文献证据，说明结论边界。'),
 dict(kind='diesel',name='柴油机',source='marine-4',channel='4',model='02928053-6520-4c20-9faf-b509743b3f3f',figures=2,question='验收示例：分析柴油机进气滤清器压差趋势、多变量状态检测和相关文献证据，说明结论边界。'),
]

def req(c,method,url,expected=200,**kw):
    r=c.request(method,url,**kw)
    assert r.status_code==expected,(url,r.status_code,r.text[:400])
    return r

def post(c,url,**fields):return req(c,'POST',url,data=fields).json()
def get(c,url):return req(c,'GET',url).json()

def check_report(client,record,config):
    rid=record['id'];path='/report-lab/run/'+rid
    r=get(client,path)
    assert r['id']==rid and r['replay']=='verified'
    assert r['figures']==config['figures'],(rid,r['figures'])
    assert r['html'].count('data:image/png;base64,')==config['figures']
    assert rid in r['html'] and config['model'] in r['html'] and 'SHA-256' in r['html']
    raw=req(client,'GET',path+'/charts').content
    with ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        names=z.namelist()
        assert sum(n.endswith('.png') for n in names)==config['figures']
        assert sum(n.endswith('.svg') for n in names)==config['figures']
        for name in names:
            if name.endswith('.png'):assert z.read(name).startswith(b'\x89PNG\r\n\x1a\n')
            if name.endswith('.svg'):assert b'<svg' in z.read(name)
        for name in ('report.html','manifest.json','data/wave.csv','data/model_predictions.csv','data/model_label_comparison.csv'):
            assert name in names,name
        manifest=json.loads(z.read('manifest.json'))
        assert manifest['experiment']==record and manifest['signal_replay']=='verified'
        assert rid.encode() in z.read('report.html')
        rows=list(csv.DictReader(io.StringIO(z.read('data/wave.csv').decode('utf-8-sig'))))
        times=[float(row['time_s']) for row in rows]
        assert len(times)>1 and all(b>a for a,b in zip(times,times[1:]))
        freq={'data/fft.csv','data/envelope.csv','data/stft.csv'}
        assert (freq<=set(names)) if config['kind']=='bearing' else not freq.intersection(names)
    return {'figures':r['figures'],'zip_bytes':len(raw),'replay':r['replay']}

def verify_sample(client,config,project):
    source,channel,model=(config[v] for v in ('source','channel','model'))
    assert model in {m['id'] for m in get(client,'/workflow/models?source='+source)['models']}
    c=post(client,'/case-lab/create',title='验收示例 · '+config['name'],source=source,channel=channel,model_id=model)
    cid=c['id'];assert c['source_current'] and c['model']['source_role']=='test' and not c['turns']
    d=post(client,'/case-lab/plan',case_id=cid,question=config['question'],mode='all',reuse='false')['draft']
    assert not d['vmd'] and [s['tool'] for s in d['steps']]==['signal','model','refs']
    assert all(s['action']=='run' for s in d['steps'])
    c=post(client,'/case-lab/execute',case_id=cid,plan_id=d['id']);turn=c['turns'][-1]
    assert turn['state']=='completed',[(x['tool'],x['state'],x.get('error')) for x in turn['steps']]
    assert all(x['evidence']['verification']=='verified' for x in turn['steps'])
    rid=turn['run_id'];record=get(client,'/workflow/history/'+rid)
    assert {s['ref']['run_id'] for s in turn['steps']}=={rid}
    assert c['source_current'] and record['planner']['type'] in ('local','manual')
    r=summaries(record)
    assert all(r[k+'_state']=='verified' for k in ('signal','model','refs')) and r['ref_count']>0
    mo=c['memory']['model']['evidence']['output'];a=mo['model_artifact']
    assert a['id']==model and a['source']==source and a['replay']=='verified' and a['source_role']=='test'
    sig=c['memory']['signal']['evidence']['output']
    if config['kind']=='bearing':
        assert sig['fs']==12000 and not sig['timed'] and sig['peaks']
        x=r['model']['accuracy'][0];metric={'correct':x['correct'],'total':x['total'],'fraction':x['rate']}
        assert x['total']==a['record_metrics']['support']
    else:
        assert sig['timed'] and sig['fs'] is None and sig['interval'] and not sig['peaks'] and not record['vmd']
        metric={**r['model']['counts'],'recall':r['model']['recall'],'fpr':r['model']['fpr']}
        assert sum(r['model']['counts'].values())==a['record_metrics']['support']
    assert get(client,'/research-center/record/workflow/'+rid)['verification']['source_current']
    report=check_report(client,record,config)
    # Review must not recompute or create a second workflow.
    n=len(list(w.DIR.glob('*.json')))
    rev=post(client,'/case-lab/plan',case_id=cid,question='仅回顾已有历史证据，不重新计算。',mode='review',reuse='true')['draft']
    assert all(s['action']=='reuse' for s in rev['steps'])
    c=post(client,'/case-lab/execute',case_id=cid,plan_id=rev['id'])
    assert c['turns'][-1]['state']=='completed' and c['turns'][-1]['run_id'] is None
    assert len(list(w.DIR.glob('*.json')))==n
    assert {s['ref']['run_id'] for s in c['turns'][-1]['steps']}=={rid}
    req(client,'POST','/case-lab/execute',409,data={'case_id':cid,'plan_id':rev['id']})
    project=post(client,'/research-center/project/'+project['id']+'/members',revision=project['revision'],
                 items_json=json.dumps(project['items']+[{'type':'case','id':cid}]))
    print('PASS:',config['kind'],source,'3 verified tools, saved-model replay,',report['figures'],'figures, ZIP, review',flush=True)
    return project,{'kind':config['kind'],'name':config['name'],'source':source,'label':record['source']['label'],
                    'channel':sig['channel'],'unit':sig['unit'],'samples':sig['count'],'fs':sig['fs'],'timed':sig['timed'],
                    'case_id':cid,'run_id':rid,'model_id':model,'model_name':a['name'],'result':metric,
                    'model_title':mo['title'],'ref_count':r['ref_count'],'report':report,'evidence':3,'review_reused':True}

def verify_all(client):
    project=post(client,'/research-center/project',title=TITLE,status='completed',
                 question='验证两类公开实验的本地科研流程，而不是验证现场设备的可靠性。',
                 note='系统验收示例，保存真实独立留出推理、原始工具证据和报告引用。未调用 DeepSeek，未训练新模型。')
    samples=[]
    for config in SAMPLES:
        project,result=verify_sample(client,config,project);samples.append(result)
    path='/research-center/project/'+project['id'];d=get(client,path)
    assert not d['broken']
    found={(n['ref']['type'],n['ref']['id']) for n in d['nodes']}
    for v in samples:
        assert {('data',v['source']),('training',v['model_id']),('case',v['case_id']),('workflow',v['run_id'])}<=found
    with ZipFile(io.BytesIO(req(client,'GET',path+'/export').content)) as z:
        assert z.testzip() is None
        hashes=json.loads(z.read('sha256_manifest.json'))
        assert all(sha256(z.read(name)).hexdigest()==h for name,h in hashes.items())
        assert not json.loads(z.read('export_status.json'))['record_errors']
        for v in samples:
            assert 'records/case/'+v['case_id']+'.json' in hashes and 'records/workflow/'+v['run_id']+'.json' in hashes
        assert not any(x.endswith(('.env','.joblib','.mat')) for x in z.namelist())
    mix=get(client,'/report-lab/compare?ids='+','.join(v['run_id'] for v in samples))
    assert mix['groups']==0 and mix['figures']==0
    r=w.load(samples[0]['run_id']);altered=json.loads(json.dumps(r));altered['steps'][0]['output']['count']+=1
    assert replay_signal(altered)[1]=='mismatch'
    altered=json.loads(json.dumps(r));altered['steps'][0]['result_sha256']='0'*64
    assert replay_signal(altered)[1]=='result_changed'
    print('PASS: project lineage, ZIP checksums, mixed-domain separation, invalid evidence rejection',flush=True)
    return {'schema':1,'verified_at':w.now(),'project_id':project['id'],'samples':samples,
            'checks':{'project_lineage':True,'project_export':True,'mixed_domain_separated':True,'corruption_rejected':True},
            'external_calls':0,'new_training_runs':0}

def publish(result,pairs):
    # Only new files; no overwrite. The marker is created last.
    if MARKER.exists():raise RuntimeError('Acceptance sample already published.')
    files=[]
    for src,dst in pairs:
        dst.mkdir(parents=True,exist_ok=True)
        for p in src.glob('*.json'):
            target=dst/p.name
            if target.exists():raise RuntimeError('Archive already exists: '+str(target))
            files.append((target,p.read_bytes()))
    files.append((MARKER,json.dumps(result,ensure_ascii=False,indent=2).encode('utf8')))
    created=[]
    try:
        for target,contents in files:
            with target.open('xb') as f:
                created.append(target);f.write(contents)
    except Exception:
        for target in reversed(created):target.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser();p.add_argument('--publish',action='store_true');args=p.parse_args()
    if args.publish and MARKER.exists():raise SystemExit('Already published; use the default isolated test.')
    original=(cases.DIR,w.DIR,center.DIR)
    with TemporaryDirectory(dir=w.ROOT/'private') as directory:
        root=Path(directory);isolated=(root/'cases',root/'runs',root/'projects')
        with patch.object(cases,'DIR',isolated[0]),patch.object(w,'DIR',isolated[1]),patch.object(center,'DIR',isolated[2]),patch('urllib.request.urlopen',side_effect=AssertionError('External network forbidden during acceptance')):
            client=TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'})
            result=verify_all(client)
        if args.publish:publish(result,zip(isolated,original))
        print(json.dumps(result,ensure_ascii=True),flush=True)
if __name__=='__main__':main()


