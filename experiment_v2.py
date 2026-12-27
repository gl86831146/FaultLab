"""CWRU 12k drive-end, 7 mil faults. No remote downloads or persistent uploads."""
import hashlib, re
from io import BytesIO
import numpy as np
from scipy.io import loadmat
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from fastapi import APIRouter, Form, Header, HTTPException, UploadFile

router=APIRouter()
labels=['内圈','滚动体','外圈（6 点）']
codes={start+hp:(i,hp) for i,start in enumerate((105,118,130)) for hp in range(4)}
N=2048

def read(raw):
    if len(raw)>8_000_000: raise ValueError('文件超过 8 MB')
    d=loadmat(BytesIO(raw),squeeze_me=True)
    keys=[k for k in d if re.fullmatch(r'X\d+_DE_time',k,re.I)]
    if len(keys)!=1: raise ValueError('需包含单一 X编号_DE_time 通道')
    code=int(keys[0][1:].split('_')[0])
    if code not in codes: raise ValueError('请选择表中列出的 12 kHz 驱动端编号')
    x=np.asarray(d[keys[0]])
    if x.ndim!=1 or x.dtype.kind not in 'fiu' or not 5*N<=len(x)<=500000: raise ValueError('信号格式或长度不符')
    x=x.astype(float)
    if not np.isfinite(x).all() or abs(x).max()>1e9 or x.std()<1e-12: raise ValueError('信号无效')
    return code,x

def features(x):
    a=x[:len(x)//N*N].reshape(-1,N)
    a=a-a.mean(axis=1,keepdims=True)
    rms=np.sqrt((a*a).mean(axis=1))
    if (rms<1e-12).any(): raise ValueError('数据包含恒定信号窗口')
    peak=np.abs(a).max(axis=1)
    kurt=((a/rms[:,None])**4).mean(axis=1)-3
    power=abs(np.fft.rfft(a*np.hanning(N),axis=1)[:,:-1])**2
    bands=power.reshape(len(a),8,-1).sum(axis=-1)
    bands/=np.maximum(bands.sum(axis=1,keepdims=True),1e-30)
    return np.column_stack((rms,peak,peak/rms,kurt,bands))

def evaluate(records,hold):
    if hold not in range(4):raise ValueError('测试负载无效')
    seen=set(); ids=set(); groups=[[],[]]; counts=np.zeros((2,3),int)
    for code,x in records:
        y,hp=codes[code]
        digest=hashlib.sha256(x.tobytes()).digest()
        if digest in seen or code in ids:raise ValueError('信号或编号重复，已停止实验')
        seen.add(digest);ids.add(code)
        split=int(hp==hold)
        f=features(x)
        counts[split,y]+=len(f)
        groups[split].append((code,f,np.full(len(f),y)))
    if not counts.all():raise ValueError('训练组及留出组均须包含三类故障')
    if any(sum(int(c in ids) for c in codes if codes[c][1]==h) not in (0,3) for h in range(4)):raise ValueError('每个选中负载需有完整的三类记录')
    train,test=groups
    model=RandomForestClassifier(n_estimators=120,random_state=42,class_weight='balanced',n_jobs=1)
    model.fit(np.vstack([r[1] for r in train]),np.concatenate([r[2] for r in train]))
    truth=np.concatenate([r[2] for r in test])
    pred=model.predict(np.vstack([r[1] for r in test]))
    summary=classification_report(truth,pred,labels=[0,1,2],output_dict=True,zero_division=0)
    return dict(labels=labels,hold=hold,counts=counts.tolist(),train=[r[0] for r in train],test=[r[0] for r in test],
                matrix=confusion_matrix(truth,pred,labels=[0,1,2]).tolist(),accuracy=summary['accuracy'],
                macro=summary['macro avg']['f1-score'],per_class=[summary[str(i)] for i in range(3)])

@router.post('/experiment')
def experiment(files:list[UploadFile],hold:int=Form(),x_local:str=Header('')):
    if x_local!='1': raise HTTPException(403,'请从本地页面提交')
    if not 6<=len(files)<=12: raise HTTPException(400,'请选择 6 至 12 份 MAT 文件')
    try:
        return evaluate([read(f.file.read(8000001)) for f in files],hold)
    except ValueError as e:raise HTTPException(400,str(e)[:150])
    except Exception:raise HTTPException(400,'无法解析，请使用原始 MATLAB 文件')

@router.post('/experiment/builtin')
def builtin(x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从平台运行')
    from benchmark import run
    return run()
