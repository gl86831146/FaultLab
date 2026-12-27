"""Beginner baseline experiments: grouped holdout, CPU-only, never tune on test."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import json,io,zipfile,platform,time
import numpy as np
import sklearn,scipy
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import LinearSVC
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.metrics import confusion_matrix
from threadpoolctl import threadpool_limits
from signal_lab import router as sig
from diesel_lab.train import load as load_marine
from agent_lab.models import MARINE_SHA,HEAD

ROOT=Path(__file__).resolve().parents[1]
BEARING_LABELS=['正常','内圈','滚动体','外圈（6 点）']
DIESEL_LABELS=['正常（故障引入前）','异常']
EXPECTED=json.loads((ROOT/'four/hashes.json').read_text('utf8'))
VERSION=1

def hashfile(path):
    h=sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def options():
    sources=sig.catalog()['sources']
    bearing=[{**s,'hold':sig.CODES[int(s['id'][5:])][1]} for s in sources if s['kind']=='bearing']
    diesel=[s for s in sources if s['kind']=='diesel']
    return {'bearing':bearing,'diesel':diesel,'windows':[1024,2048,4096],'trees':[60,120,180],'svm_c':[.1,1,10],'seeds':[42,0,2026]}

def config(kind,algorithm,hold,window,trees,c,seed):
    if kind not in ('bearing','diesel') or algorithm not in ('rf','svm'):raise ValueError('仅支持轴承/柴油机及随机森林/线性 SVM。')
    if kind=='bearing' and hold not in [str(i) for i in range(4)]:raise ValueError('请选择一个完整测试负载。')
    if kind=='diesel' and hold not in [f'marine-{i}' for i in range(15)]:raise ValueError('请选择一整份柴油机测试试验。')
    if window not in (1024,2048,4096) or trees not in (60,120,180) or c not in (.1,1,10) or seed not in (42,0,2026):raise ValueError('训练参数超出入门版范围。')
    return {'kind':kind,'algorithm':algorithm,'hold':hold,'window':window if kind=='bearing' else None,
            'trees':trees if algorithm=='rf' else None,'c':c if algorithm=='svm' else None,'seed':seed,
            'training_stride':1 if kind=='bearing' else 10,'schema':VERSION}

def bearing_features(x,n):
    a=x[:len(x)//n*n].reshape(-1,n)
    a=a-a.mean(axis=1,keepdims=True)
    rms=np.sqrt(np.mean(a*a,axis=1))
    if len(a)==0 or np.any(rms<1e-12) or not np.isfinite(a).all():raise ValueError('窗口不足或包含无效/恒定信号。')
    peak=np.abs(a).max(axis=1)
    kurt=np.mean((a/rms[:,None])**4,axis=1)-3
    p=np.abs(np.fft.rfft(a*np.hanning(n),axis=1)[:,:-1])**2
    bands=p.reshape(len(a),8,-1).sum(axis=-1)
    bands/=np.maximum(bands.sum(axis=1,keepdims=True),1e-30)
    return np.column_stack((rms,peak,peak/rms,kurt,bands))

def bearing_data(cfg):
    rows=[];manifest=[];seen=set()
    n=cfg['window']
    for y,start in enumerate((97,105,118,130)):
        for hp in range(4):
            code=start+hp;p=sig.bearing_path(code);digest=hashfile(p)
            if digest!=EXPECTED[str(code)] or digest in seen:raise ValueError('公开轴承原始文件校验失败或重复：'+str(code))
            seen.add(digest);x,fs,_=sig.cwru(code)
            if fs!=12000:raise ValueError('轴承采样率不同。')
            a=bearing_features(x,n);role='test' if hp==int(cfg['hold']) else 'train'
            rows.append({'id':f'cwru-{code}','name':f'{code} · {BEARING_LABELS[y]} · {hp} HP','group':str(hp)+' HP','role':role,
                         'X':a,'y':np.full(len(a),y,dtype=int),'index':np.arange(len(a))*n,'raw_count':len(x),'discarded':len(x)%n})
            manifest.append({'id':f'cwru-{code}','path':p.relative_to(ROOT).as_posix(),'sha256':digest,'native_fs':48000 if code<105 else 12000,'analysis_fs':12000,'role':role})
    features=['去均值 RMS (g)','去均值峰值 (g)','峰值因子','超额峭度']+[f'相对频带能量 {i+1}（{i*750}–{(i+1)*750} Hz）' for i in range(8)]
    return rows,manifest,features,BEARING_LABELS

def diesel_data(cfg):
    p=ROOT/'diesel_lab/marine.zip';raw=p.read_bytes();digest=sha256(raw).hexdigest()
    if digest!=MARINE_SHA:raise ValueError('柴油机 ZIP 原始文件校验失败。')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:runs,features=load_marine(z)
    files=sig.marine_files()
    if features!=HEAD or len(runs)!=15 or len(files)!=15:raise ValueError('柴油机试验或通道清单不匹配。')
    byfile={f:(name,x,y) for name,f,x,y in runs}
    rows=[];manifest=[]
    for i,(path,name) in enumerate(files):
        source=f'marine-{i}';filename=path.split('/')[-1]
        if filename not in byfile:raise ValueError('试验记录索引不匹配。')
        _,x,y=byfile[filename];role='test' if source==cfg['hold'] else 'train'
        stride=1 if role=='test' else cfg['training_stride']
        x=np.array(x,dtype=float,copy=True);x[~np.isfinite(x)]=np.nan
        rows.append({'id':source,'name':name,'group':source,'role':role,'X':x[::stride],'y':y[::stride],
                     'index':np.arange(len(y))[::stride],'raw_count':len(y),'discarded':0})
        manifest.append({'id':source,'path':'diesel_lab/marine.zip','zip_member':path,'sha256':digest,'role':role})
    return rows,manifest,list(features),DIESEL_LABELS

def dataset(cfg):
    rows,manifest,features,labels=bearing_data(cfg) if cfg['kind']=='bearing' else diesel_data(cfg)
    train=[r for r in rows if r['role']=='train'];test=[r for r in rows if r['role']=='test']
    assert len(train)==(12 if cfg['kind']=='bearing' else 14) and len(test)==(4 if cfg['kind']=='bearing' else 1)
    if {r['group'] for r in train}&{r['group'] for r in test}:raise ValueError('训练和测试组重叠，停止训练。')
    if len(np.unique(np.concatenate([r['y'] for r in train])))!=len(labels):raise ValueError('训练集未覆盖所有类别。')
    return train,test,manifest,features,labels

def model_for(cfg):
    steps=[]
    if cfg['kind']=='diesel':steps.append(SimpleImputer(strategy='median',keep_empty_features=True))
    if cfg['algorithm']=='rf':
        steps.append(RandomForestClassifier(n_estimators=cfg['trees'],class_weight='balanced',min_samples_leaf=2 if cfg['kind']=='bearing' else 5,random_state=cfg['seed'],n_jobs=1))
    else:
        steps.extend([StandardScaler(),LinearSVC(C=cfg['c'],class_weight='balanced',random_state=cfg['seed'],dual='auto',max_iter=5000)])
    return make_pipeline(*steps)

def div(a,b):return a/b if b else None
def scores(y,p,k):
    cm=confusion_matrix(y,p,labels=np.arange(k)).astype(int)
    classes=[]
    for i in range(k):
        tp=int(cm[i,i]);actual=int(cm[i].sum());predicted=int(cm[:,i].sum())
        classes.append({'class':i,'support':actual,'predicted':predicted,'precision':div(tp,predicted),
                        'recall':div(tp,actual),'f1':div(2*tp,actual+predicted)})
    included=[v for v in classes if v['support']>0]
    return {'matrix':cm.tolist(),'accuracy':div(int(cm.trace()),int(cm.sum())),
        'macro_f1':float(np.mean([v['f1'] for v in included])) if included else None,
        'balanced_accuracy':float(np.mean([v['recall'] for v in included])) if included else None,
        'per_class':classes,'support':int(cm.sum()),'classes_present':len(included)}

def split_summary(rows,k):
    return [{'id':r['id'],'name':r['name'],'group':r['group'],'role':r['role'],'raw_count':r['raw_count'],
        'samples':len(r['y']),'discarded':r['discarded'],'class_counts':np.bincount(r['y'],minlength=k).tolist()} for r in rows]

def evaluate(model,test,k):
    y=[];p=[];per=[];predictions=[]
    for r in test:
        result=model.predict(r['X']).astype(int);actual=r['y']
        y.append(actual);p.append(result)
        per.append({'id':r['id'],'name':r['name'],**scores(actual,result,k)})
        predictions.extend((r['id'],int(idx),int(a),int(b)) for idx,a,b in zip(r['index'],actual,result))
    return scores(np.concatenate(y),np.concatenate(p),k),per,predictions

def run(cfg):
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    clock=time.perf_counter();train,test,manifest,features,labels=dataset(cfg);prep=round(time.perf_counter()-clock,3)
    x=np.vstack([r['X'] for r in train]);y=np.concatenate([r['y'] for r in train])
    model=model_for(cfg);clock=time.perf_counter()
    with warnings.catch_warnings(record=True) as found,threadpool_limits(limits=1):
        warnings.simplefilter('always',ConvergenceWarning)
        model.fit(x,y)
        fit=round(time.perf_counter()-clock,3);clock=time.perf_counter()
        metrics,per,predictions=evaluate(model,test,len(labels));test_sec=round(time.perf_counter()-clock,3)
    converged=not any(issubclass(w.category,ConvergenceWarning) for w in found)
    if cfg['kind']=='bearing':
        method='驱动端 12 kHz 信号；不重叠固定窗口；去均值 RMS、峰值、峰值因子、超额峭度及 8 个相对频带能量。全负载留出；正常原始 48 kHz 重采样至 12 kHz。'
        limitation='仅 16 条 CWRU 单台架记录，采集率及工况与现场设备可能不同；窗口不是独立设备样本。单次留出不能证明跨设备泛化。'
    else:
        method='使用现有 25 项测量通道，排除时间、故障标签和派生功率；每隔 10 点取训练样本，完整留出试验逐点测试；训练集各列中位数填补。'
        limitation='同一柴油机台架的带标签试验，仅识别正常/异常，不定位部件；无对应测试类别的召回率不定义。不同试验、工况和现场设备仍需验证。'
    steps='随机森林（类别权重平衡）' if cfg['algorithm']=='rf' else '线性 SVM（训练集标准化、类别权重平衡）'
    info={'config':cfg,'algorithm_name':steps,'method':method,'limitation':limitation,'labels':labels,'feature_names':features,'source_manifest':manifest,
          'split':split_summary(train+test,len(labels)),'metrics':metrics,'per_record':per,'converged':converged,
          'timing':{'preparation_s':prep,'training_s':fit,'testing_s':test_sec},
          'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__},
          'code_sha256':{n:hashfile(ROOT/n) for n in ('training_lab/core.py','signal_lab/router.py','diesel_lab/train.py','agent_lab/models.py')},
          'created':datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}
    return info,model,predictions
