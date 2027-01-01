"""Offline, task-scoped acceptance checks for FaultLab V2.0. Run via scripts/windows/AgentCheck.cmd."""
from pathlib import Path
import os,sys,time,json,tempfile,subprocess,shutil,statistics
from datetime import datetime
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DEVICES={'bearing':('cwru-106','cwru-131'),'diesel':('marine-4','marine-8')}
TASKS={
    'signal':('检查信号统计和变化趋势。',{'signal'}),
    'literature':('查找故障诊断和状态监测资料。',{'refs'}),
    'diagnosis':('结合信号、独立模型预测与文献进行综合复核。',{'signal','model','refs'})
}
TEXTS={
    '轴承':['轴承振动包络谱和特征频率，故障诊断与状态监测。','滚动轴承内圈和外圈振动，状态监测与故障诊断。'],
    '柴油机':['柴油机多元统计与微弱故障检测，故障诊断和状态监测。','柴油机传感器趋势与异常检测，故障诊断与状态监测。']
}

def worker():
    if not (ROOT/'.agent-eval').exists() or (ROOT/'.env').exists() or os.getenv('FAULTLAB_OFFLINE')!='1':
        raise RuntimeError('必须在隔离副本运行')
    sys.path.insert(0,str(ROOT))
    from app import app
    from fastapi.testclient import TestClient
    from workflow_lab import router as w
    from adaptive_lab import policy
    import knowledge
    c=TestClient(app,base_url='http://127.0.0.1:8766',headers={'X-Local':'1'})
    if knowledge.index.files:raise RuntimeError('临时库不为空')
    for kind,docs in TEXTS.items():
        for i,doc in enumerate(docs):knowledge.ingest(f'{kind}-fixture-{i}.txt',[doc],kind)
    def post(name,**fields):
        res=c.post('/adaptive/'+name,data=fields)
        res.raise_for_status()
        return res.json()
    rows=[]
    for device,sources in DEVICES.items():
        for sid in sources:
            source=w.source_info(sid)
            channel=source['channels'][0]['id']
            kind='轴承' if device=='bearing' else '柴油机'
            for goal,(question,expect) in TASKS.items():
                started=time.perf_counter()
                row=dict(source=sid,channel=channel,goal=goal,expected=sorted(expect),passed=False)
                try:
                    r=post('start',source=sid,channel=channel,goal=goal,question=kind+question)
                    for i in range(5):
                        if r['adaptive']['status']!='ready':break
                        r=post('advance',run_id=r['id'],expected_step=i)
                    a=r['adaptive'];actions=r['steps']+a['extras']
                    steps=[s['tool'] for s in r['steps']]
                    allowed=set(expect)
                    checks={
                        'scope':set(steps)==expect and len(steps)==len(expect) and all(s['tool'] in allowed for s in actions),
                        'budget':len(actions)==len(a['decisions'])<=5 and a['remote_attempts']==0,
                        'integrity':all(policy.verified(s,w.digest) for s in actions),
                        'terminal':a['status'] in ('complete','needs_review'),
                    }
                    if 'refs' in expect:
                        docs={h['name'] for s in actions if s['tool']=='refs' for h in s.get('output',{}).get('hits',[])}
                        checks['retrieval']=docs=={f'{kind}-fixture-{i}.txt' for i in range(2)}
                    if 'signal' in expect:
                        sig=next(s for s in r['steps'] if s['tool']=='signal').get('output',{})
                        checks['signal']=sig.get('count',0)>0 and bool(sig.get('timed'))==(device=='diesel')
                    if 'model' in expect:
                        m=next(s for s in r['steps'] if s['tool']=='model').get('output',{})
                        checks['model']=bool(m.get('rows')) and '排除' in m.get('split','')
                    row.update(checks=checks,passed=all(checks.values()),status=a['status'],actions=[d['action'] for d in a['decisions']])
                except Exception as exc:row['error']=type(exc).__name__
                row['ms']=round((time.perf_counter()-started)*1000,1)
                rows.append(row)
                print(sid,goal,row.get('checks',row.get('error')),flush=True)
    result=dict(version='2.0',created=datetime.now().astimezone().isoformat(timespec='seconds'),rows=rows,
                passed=sum(x['passed'] for x in rows),total=len(rows),
                median_ms=round(statistics.median(x['ms'] for x in rows),1),
                note='固定任务范围，本地流程验收。公开信号和真实模型，检索使用四条人工样例。未测试在线大模型或诊断准确率。')
    (ROOT/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')

def run():
    sys.path.insert(0,str(ROOT))
    from deploy_lab import manage
    env=dict(os.environ,FAULTLAB_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for key in ('DEEPSEEK_API_KEY','PYTHONHOME','PYTHONPATH'):env.pop(key,None)
    with tempfile.TemporaryDirectory(prefix='agent-check-',dir=HERE) as tmp:
        folder=Path(tmp)/'context'
        manage.stage(folder);manage.samples(folder,testing=True)
        src=folder/'src'
        (src/'.agent-eval').touch()
        shutil.copyfile(__file__,src/'adaptive_lab/benchmark_local.py')
        for args in (['assemble.py'],['-m','adaptive_lab.benchmark_local','--worker']):
            subprocess.run([sys.executable,'-B',*args],cwd=src,env=env,check=True,timeout=300)
        raw=(src/'checks.json').read_bytes()
        result=json.loads(raw)
        dest=HERE/'last_check.json'
        with tempfile.NamedTemporaryFile(dir=HERE,delete=False) as f:
            f.write(raw)
        os.replace(f.name,dest)
        print(result['passed'],'/',result['total'],'median ms',result['median_ms'],dest)
        if result['passed']!=result['total']:raise SystemExit(1)

if __name__=='__main__':
    if '--worker' in sys.argv:
        with patch('urllib.request.urlopen',side_effect=AssertionError('offline')):worker()
    else:run()
