"""Offline CWRU drive-end experiment. A run is separate from the live detector."""
from io import BytesIO
from pathlib import Path
import hashlib,re
import numpy as np
from scipy.io import loadmat
from scipy.stats import kurtosis
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, classification_report
from fastapi import APIRouter, UploadFile, HTTPException, Header, Form

router=APIRouter()
LABELS=['内圈','滚动体','外圈（6 点）']
SIZE=2048
FILES={base+hp:(i,hp) for i,base in enumerate((105,118,130)) for hp in range(4)}

def features(x):
    a=x[:len(x)//SIZE*SIZE].reshape(-1,SIZE)
    a=a-a.mean(axis=1,keepdims=True)
    rms=np.sqrt((a*a).mean(axis=1))
    peak=np.abs(a).max(axis=1)
    spectrum=np.abs(np.fft.rfft(a*np.hanning(SIZE),axis=1))[:,:-1]**2
    bands=spectrum.reshape(len(a),8,-1).sum(axis=-1)
    bands/=np.maximum(bands.sum(axis=1,keepdims=True),1e-24)
    return np.column_stack((rms,peak,peak/np.maximum(rms,1e-12),np.nan_to_num(kurtosis(a,axis=1)),bands))

def read_signal(raw):
    d=loadmat(BytesIO(raw),squeeze_me=True)
    keys=[k for k in d if re.fullmatch(r'X\d+_DE_time',k,re.I)]
    if len(keys)!=1:raise ValueError('每份文件需要一个 X编号_DE_time 驱动端振动通道')
    k=keys[0]
    code=int(k[1:].split('_')[0])
    if code not in FILES:raise ValueError('仅支持编号 105–108、118–121、130–133')
    x=np.asarray(d[k])
    if x.ndim!=1 or x.dtype.kind not in 'fiu' or not SIZE*5<=x.size<=500000:
        raise ValueError('通道需有 10240 至 500000 个实数采样点')
    x=x.astype(float)
    if not np.isfinite(x).all() or np.max(abs(x))>1e9 or np.std(x)<1e-12:
        raise ValueError('通道含无效值或恒定信号')
    return code,x

def evaluate(records,hold):
    if hold not in range(4):raise ValueError('请选择测试负载')
    seen=set()
    train=[]; test=[]; counts=np.zeros((2,3),int)
    for code,x in records:
        y,hp=FILES[code]
        digest=hashlib.sha256(x.tobytes()).digest()
        if digest in seen:raise ValueError('发现重复信号，已停止实验')
        seen.add(digest)
        split=int(hp==hold)
        f=features(x)
        counts[split,y]+=len(f)
        (test if split else train).append((code,f,np.full(len(f),y)))
    if not counts.all():raise ValueError('训练和测试负载都必须包含内圈、滚动体、外圈三类记录')
    clf=RandomForestClassifier(n_estimators=120,random_state=42,class_weight='balanced',n_jobs=1)
    clf.fit(np.vstack([f for _,f,y in train]),np.concatenate([y for _,f,y in train]))
    actual=np.concatenate([y for _,f,y in test])
    pred=clf.predict(np.vstack([f for _,f,y in test]))
    report=classification_report(actual,pred,labels=[0,1,2],output_dict=True,zero_division=0)
    return dict(labels=LABELS,hold=hold,counts=counts.tolist(),train=[r[0] for r in train],test=[r[0] for r in test],
                matrix=confusion_matrix(actual,pred,labels=[0,1,2]).tolist(),accuracy=report['accuracy'],
                macro=report['macro avg']['f1-score'],per_class=[report[str(i)] for i in range(3)])

@router.post('/experiment')
def experiment(files:list[UploadFile],hold:int=Form(),x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从平台提交')
    if not 6<=len(files)<=12:raise HTTPException(400,'请选择 6 至 12 份 MAT 文件')
    records=[]
    try:
        for f in files:
            raw=f.file.read(8000001)
            if len(raw)>8000000:raise ValueError('单文件上限 8 MB')
            code,x=read_signal(raw)
            if any(c==code for c,_ in records):raise ValueError(f'编号 {code} 重复')
            records.append((code,x))
        return evaluate(sorted(records),hold)
    except ValueError as e:raise HTTPException(400,str(e)[:160])
    except Exception:raise HTTPException(400,'无法解析，请使用 CWRU 原始 MATLAB 文件')

