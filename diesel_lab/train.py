"""Recompute from Zenodo 19857425, then run assemble.py from FaultLab."""
from pathlib import Path
import io, zipfile, hashlib, json, re
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
root=Path(__file__).resolve().parent
names={'AC_Fouling':'空冷器污损','AF_Clogging':'空气滤清器堵塞','Injector_Nozzle':'喷油嘴堵塞','Pump_Cavitation':'冷却水泵汽蚀','Turbine_Degradation':'涡轮性能下降'}
cols=[3,6,8,10,12,14,15,16,17,18,19,20,21,22,23,24,25,28,29,37,38,39,40,43,45]
def load(z,partial=False):
    runs=[]
    header=None
    for f in sorted(z.namelist()):
        if not f.endswith('.csv') or f.split('/')[-2] not in names:continue
        try:raw=z.read(f)
        except Exception:
            if partial:continue
            raise
        df=pd.read_csv(io.BytesIO(raw),skiprows=[1,2],encoding='utf-8-sig',low_memory=False)
        assert df.columns[2]=='Anomaly State' and df.shape[1]==73
        x=df.iloc[:,cols].apply(pd.to_numeric,errors='coerce')
        if header is None:header=x.columns.tolist()
        assert x.columns.tolist()==header and x.notna().all(axis=1).any(),f
        y=pd.to_numeric(df.iloc[:,2])
        assert y.isin([0,1]).all()
        name=names[f.split('/')[-2]]
        load=re.search(r'_(\d+)_Load',f)
        name+=' · '+(('单孔 / 多负载' if 'Nozzle1' in f else '双孔 / 变负载') if 'Injector' in f else load[1]+'%')
        runs.append((name,Path(f).name,x.to_numpy(),y.to_numpy(dtype=int)))
    return runs,header
def train(runs,header):
    assert len(runs)>=2
    rows=[]
    for name,file,x,y in runs:
        others=[r for r in runs if r[1]!=file]
        X=np.vstack([r[2][::10] for r in others])
        Y=np.concatenate([r[3][::10] for r in others])
        assert len(np.unique(Y))==2
        pipe=make_pipeline(SimpleImputer(strategy='median'),RandomForestClassifier(n_estimators=80,min_samples_leaf=5,class_weight='balanced',random_state=42,n_jobs=2))
        pred=pipe.fit(X,Y).predict(x)
        tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel().tolist()
        bins=np.array_split(np.arange(len(y)),min(100,len(y)))
        timeline=[[round(float(y[idx].mean()),3),round(float(pred[idx].mean()),3)] for idx in bins]
        rows.append(dict(name=name,file=file,tn=tn,fp=fp,fn=fn,tp=tp,timeline=timeline))
        print(file,tn,fp,fn,tp,flush=True)
    total={k:sum(r[k] for r in rows) for k in ('tn','fp','fn','tp')}
    n=len(rows)
    return dict(rows=rows,total=total,features=header,
      note=f'使用 {n} 份带标签的试验记录，共 {sum(total.values()):,} 个采样点。指标按测试点汇总，每次留出一整份文件。未覆盖的样本类别显示为“无对应样本”。',
      method=f'每轮用其余 {n-1} 份记录每隔 10 点取 1 点训练，留出记录全部测试。使用转速、缸压、排气温度、冷却水压力等 25 项测量值，去除时间、文件名、故障标签和派生功率。缺失值按训练集各列中位数填充。随机森林 80 棵树，最小叶节点 5，类别平衡，随机种子 42。正常指故障引入前，未使用无标签参考文件。同一台架与相似负载可能同时出现在训练和测试中。')
def compare(runs,header):
    result=train(runs,header)
    eligible=[r for r in runs if len(r[3])>100 and not r[3][:100].any()]
    variants=[]
    for name,file,x,y in eligible:
        baseline=np.nanmedian(x[:100],axis=0)
        variants.append((name,file,x[100:]-baseline,y[100:]))
    if len(variants)>=2:
        raw=train([(n,f,x[100:],y[100:]) for n,f,x,y in eligible],header)
        calibrated=train(variants,header)
        result['comparison']=[raw,calibrated]
    return result

if __name__=='__main__':
    raw=(root/'marine.zip').read_bytes()
    assert hashlib.md5(raw).hexdigest()=='f4d246c1bb46e05b26e56221acc2606c'
    runs,features=load(zipfile.ZipFile(io.BytesIO(raw)))
    assert len(runs)==15
    result=compare(runs,features)
    print(result['total'])
    (root/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
