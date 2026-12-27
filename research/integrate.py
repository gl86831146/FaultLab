"""Executed only inside the original FaultLab checkout. Never starts a server."""
from pathlib import Path
import json,sys,shutil,subprocess,tempfile,hashlib
here=Path(__file__).resolve().parent
root=here.parent
def validate(d):
    rows=d['results']
    assert len(rows)==180
    assert len({(r['model'],r['hold'],r['seed'],r['gain']) for r in rows})==180
    for name in ('RF','1D-CNN','LSTM','1D-CNN-RMS','LSTM-RMS'):
        for seed in (42,43,44):
            for gain in (1,.5,2):
                group=[r for r in rows if (r['model'],r['seed'],r['gain'])==(name,seed,gain)]
                assert sorted(r['hold'] for r in group)==[0,1,2,3]
                assert sum(sum(map(sum,r['matrix'])) for r in group)==915
                for r in group:
                    assert r['test']==[i+r['hold'] for i in [97,105,118,130]]
                    assert len(r['train'])==12 and not set(r['train'])&set(r['test'])
                    m=r['matrix']
                    assert abs(sum(m[i][i] for i in range(4))/sum(map(sum,m))-r['accuracy'])<1e-9
def inject(html):
    obj=json.loads((here/'results.json').read_text('utf8'))
    validate(obj)
    js=(here/'panel.js').read_text('utf8').replace('COMPARE_RESULTS',json.dumps(obj).replace('<',r'\u003c'))
    anchor='window.onhashchange=navigate;'
    assert html.count(anchor)==1 and 'id="experiment"' in html and '轴承四分类 · 模型对比' not in html
    return html.replace(anchor,anchor+'\n'+js+'\n')
def install():
    import os
    os.chdir(root)
    src=Path('assemble.py')
    code=src.read_text('utf-8-sig')
    marker="output=Path('index.html')"
    assert code.count(marker)==1 and 'diesel_lab' in code and Path('app.py').exists()
    for k,h in json.loads(Path('four/hashes.json').read_text()).items():
        p=Path('four/normal' if int(k)<105 else 'cwru_lab/data')/(k+'.mat')
        assert hashlib.sha256(p.read_bytes()).hexdigest()==h
    b=Path(tempfile.mkdtemp(prefix='backup-models-',dir='private'))
    for f in ['assemble.py','index.html','diesel_lab/metrics.json']:shutil.copy2(f,b/Path(f).name)
    try:
        metric=Path('diesel_lab/metrics.json')
        d=json.loads(metric.read_text('utf-8-sig'))
        if len(d['rows'])!=15 or '分批验证' in d['note']:
            subprocess.run([sys.executable,'diesel_lab/train.py'],check=True)
        d=json.loads(metric.read_text('utf-8-sig'))
        assert len(d['rows'])==15 and len(set(r['file'] for r in d['rows']))==15
        if 'from research.integrate import inject' not in code:
            src.write_text(code.replace(marker,'from research.integrate import inject\ns=inject(s)\n'+marker),'utf8')
        subprocess.run([sys.executable,'assemble.py'],check=True)
        subprocess.run(['node','private/check_marine.cjs'],check=True)
        print(d['total'],b)
    except BaseException:
        for f in ['assemble.py','index.html','diesel_lab/metrics.json']:shutil.copy2(b/Path(f).name,f)
        raise
if __name__=='__main__':install()
