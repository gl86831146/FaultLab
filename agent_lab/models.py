"""Local inference models. A matching benchmark record is held out before fitting."""
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import io,json,zipfile
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample_poly
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from experiment_v2 import features,read
from diesel_lab.train import load
ROOT=Path(__file__).resolve().parents[1]
HASHES=json.loads((ROOT/'four/hashes.json').read_text())
HEAD=json.loads((ROOT/'diesel_lab/metrics.json').read_text('utf8'))['features']
LABELS=['正常','内圈','滚动体','外圈（6 点）']

def tensor(x):
    # RMS normalization, then 16 frames of 16 log spectral bands.
    a=x[:len(x)//2048*2048].reshape(-1,2048)
    a=a-a.mean(1,keepdims=True)
    a=a/np.maximum(a.std(1,keepdims=True),1e-12)
    f=a.reshape(-1,16,128)
    p=np.abs(np.fft.rfft((f-f.mean(2,keepdims=True))*np.hanning(128),axis=2)[:,:,1:])
    return np.log(1e-7+p.reshape(-1,16,16,4).mean(-1))

def conv(x):
    return np.lib.stride_tricks.sliding_window_view(x,3,axis=1).reshape(len(x),14,48).copy()

def fit_cnn(x,y):
    # Width-3 shared 1D convolution, ReLU, global average pool, softmax. Adam optimizer.
    rng=np.random.default_rng(42)
    mu=x.mean((0,1)); sd=x.std((0,1)).clip(min=1e-5)
    x=conv((x-mu)/sd)
    w,b,v,c=params=[rng.normal(0,.18,(48,24)),np.zeros(24),rng.normal(0,.2,(24,4)),np.zeros(4)]
    m=[np.zeros_like(a) for a in params]; s=[np.zeros_like(a) for a in params]
    step=0
    for epoch in range(12):
        order=rng.permutation(len(y))
        for i in range(0,len(y),64):
            k=order[i:i+64]; t=x[k]; h=np.maximum(0,t@w+b)
            pool=h.mean(1); logits=pool@v+c
            prob=np.exp(logits-logits.max(1,keepdims=True))
            g=(prob/prob.sum(1,keepdims=True)-np.eye(4)[y[k]])/len(k)
            dh=(g@v.T)[:,None,:]*(h>0)/14
            grads=[t.reshape(-1,48).T@dh.reshape(-1,24),dh.sum((0,1)),pool.T@g,g.sum(0)]
            step+=1
            for j,d in enumerate(grads):
                m[j]=.9*m[j]+.1*d
                s[j]=.999*s[j]+.001*d*d
                params[j]-=.003*(m[j]/(1-.9**step))/(np.sqrt(s[j]/(1-.999**step))+1e-8)
    return mu,sd,w,b,v,c

@lru_cache(1)
def records():
    rows={}
    for y,start in enumerate([97,105,118,130]):
        for h in range(4):
            n=start+h
            raw=(ROOT/('four/normal' if not y else 'cwru_lab/data')/f'{n}.mat').read_bytes()
            if sha256(raw).hexdigest()!=HASHES[str(n)]:raise ValueError('轴承训练文件校验失败')
            x=read(raw)[1] if y else resample_poly(loadmat(io.BytesIO(raw))[f'X{n:03}_DE_time'].ravel(),1,4)
            rows[n]=(x,h,y,features(x),tensor(x))
    return rows

@lru_cache(5)
def bearing_model(hold):
    train=[r for r in records().values() if r[1]!=hold]
    y=np.concatenate([np.full(len(r[3]),r[2]) for r in train])
    rf=RandomForestClassifier(n_estimators=120,class_weight='balanced',random_state=42,n_jobs=1).fit(np.vstack([r[3] for r in train]),y)
    with threadpool_limits(limits=1,user_api='blas'):
        cnn=fit_cnn(np.vstack([r[4] for r in train]),y)
    return rf,cnn

def bearing(x):
    hold=next((h for a,h,*_ in records().values() if len(a)==len(x) and np.allclose(a,x,rtol=1e-7,atol=1e-10)),None)
    rf,(mu,sd,w,b,v,c)=bearing_model(hold)
    forest=rf.predict(features(x))
    logits=np.maximum(0,conv((tensor(x)-mu)/sd)@w+b).mean(1)@v+c
    return hold,forest,logits.argmax(1)

@lru_cache(1)
def marine():
    raw=(ROOT/'diesel_lab/marine.zip').read_bytes()
    if not sha256(raw).hexdigest()==MARINE_SHA:raise ValueError('柴油机训练文件校验失败')
    runs,header=load(zipfile.ZipFile(io.BytesIO(raw)))
    if header!=HEAD or len(runs)!=15:raise ValueError('训练通道不一致')
    return runs

@lru_cache(3)
def diesel_model(hold):
    rows=[r for i,r in enumerate(marine()) if i!=hold]
    X=np.vstack([r[2][::10] for r in rows])
    Y=np.concatenate([r[3][::10] for r in rows])
    return make_pipeline(SimpleImputer(strategy='median'),RandomForestClassifier(n_estimators=80,min_samples_leaf=5,class_weight='balanced',random_state=42,n_jobs=2)).fit(X,Y)

def diesel(x):
    hold=next((i for i,(_,_,a,_) in enumerate(marine()) if a.shape==x.shape and np.allclose(a,x,rtol=1e-7,atol=1e-10,equal_nan=True)),None)
    return hold,diesel_model(hold).predict(x)
MARINE_SHA='3fba7aa0c288ae1bc05383fb54bf67cbde209d61b26e3e811d4bc2f22f97442b'
