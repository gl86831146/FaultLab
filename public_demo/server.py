"""Public teaching demo; never mounts the desktop app or any private files.

Bounded synthetic examples, original FaultLab signal and bearing features,
real small CPU model training, TF-IDF retrieval, policy-selected tool calls.
Public requests are read-only, all compute is fixed-size and single-threaded.
"""
from __future__ import annotations

import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('MKL_NUM_THREADS', '1')
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from time import perf_counter
from typing import Literal
import hashlib
import json
import re

import numpy as np
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from signal_lab.core import regular, metrics, peaks, spectrum
from experiment_v2 import features as bearing_features

ROOT = Path(__file__).resolve().parent
app = FastAPI(title='FaultLab V2.0 Public Demo', docs_url=None, redoc_url=None, openapi_url=None)
LOCK = BoundedSemaphore(1)
Case = Literal['bearing-normal','bearing-inner','bearing-outer','diesel-normal','diesel-blockage']
Scope = Literal['all','signal','model','retrieval']
CASES = {
    'bearing-normal': ('bearing','正常轴承',0),
    'bearing-inner': ('bearing','轴承内圈冲击',1),
    'bearing-outer': ('bearing','轴承外圈冲击',2),
    'diesel-normal': ('diesel','柴油机正常过程',0),
    'diesel-blockage': ('diesel','柴油机进气阻力升高',1),
}
LABELS = {'bearing':['正常','内圈冲击','外圈冲击'], 'diesel':['正常过程','进气阻力升高']}
NOTES = [
    ('N1','振动时域特征','轴承 bearing 振动幅值、RMS、峰值因子、峭度用于量化冲击。高峭度可能由瞬态、噪声或其他异常造成，不能单独确定故障位置。'),
    ('N2','轴承包络谱','包络 envelope Hilbert 解调可观察重复冲击。内圈 BPFI、外圈 BPFO 特征频率要根据转速和轴承几何计算，结合谐波、边带及工况核对。模拟频率不是实际轴承特征频率。'),
    ('N3','柴油机进气系统','柴油机 diesel engine 空气滤清器或进气通路阻力升高时，可关注压差、增压压力、负载和排温等多变量变化。应先排除工况改变和传感器漂移。压差升高不足以独立确认堵塞。'),
    ('N4','模型训练与验证','随机森林 random forest 从标注特征学习分类。训练集与测试集应按独立记录或工况划分，避免把同一连续记录的相邻窗口分到两组。准确率、宏平均 F1 与混淆矩阵用于评价。'),
    ('N5','文献检索与引用','TF-IDF 计算查询与文本的词项相似度，检索分数不是事实置信度。RAG 把命中原文交给生成模型；需检查原文、实验对象和适用条件。此公开版只检索原创知识卡，不使用私人论文或在线生成。'),
    ('N6','Agent 工具决策','研究 Agent 先提出任务范围，根据中间证据选择信号分析、模型诊断和知识检索，并记录执行顺序。工具成功不等于诊断正确，证据不足时应标注局限，保留可复核结果。'),
]


@app.middleware('http')
async def public_boundary(request: Request, call_next):
    # Don't mount any legacy account, upload, training or filesystem routes.
    if request.method not in ('GET','HEAD'):
        return JSONResponse({'detail':'公开演示不接受上传或写入。'}, status_code=405)
    if len(request.scope.get('query_string', b'')) > 1800:
        return JSONResponse({'detail':'查询过长。'}, status_code=414)
    res = await call_next(request)
    res.headers['X-Content-Type-Options'] = 'nosniff'
    res.headers['X-Frame-Options'] = 'DENY'
    res.headers['Referrer-Policy'] = 'no-referrer'
    res.headers['Content-Security-Policy'] = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"
    res.headers['Cache-Control'] = 'no-store'
    return res


def generate(device: str, label: int, seed: int):
    """Independent simulated records, not data downloaded from CWRU/Zenodo."""
    rng = np.random.default_rng(seed)
    if device == 'bearing':
        fs, n = 2048, 4096
        t = np.arange(n)/fs
        x = (.14+rng.uniform(-.035,.035))*np.sin(2*np.pi*rng.uniform(27,33)*t+rng.uniform(0,6.28)) + rng.normal(0,.075,n)
        if label:
            freq = rng.uniform(113,127) if label == 1 else rng.uniform(76,84)
            # Periodic impulses excite a damped resonance; independently jitter record parameters.
            pos = np.arange(rng.uniform(0,1/freq),t[-1],1/freq)
            j = np.clip((pos*fs).astype(int),0,n-1)
            impulse = np.zeros(n)
            impulse[j] = rng.uniform(.28,.52,len(j)) * (1+.28*np.sin(2*np.pi*30*pos) if label==1 else 1)
            ring = np.exp(-np.arange(35)/rng.uniform(4,7))*np.sin(2*np.pi*rng.uniform(520,630)*np.arange(35)/fs)
            x += np.convolve(impulse,ring,'full')[:n]
        return fs,x
    fs, n = 20, 1024
    t = np.arange(n)/fs
    x = rng.uniform(110,130)+2*np.sin(2*np.pi*.1*t)+rng.normal(0,3.5,n)
    if label:
        x += rng.uniform(20,35)+rng.uniform(25,40)*np.clip((t-12)/20,0,1)
    return fs,x


def feature(device, x):
    if device=='bearing':
        # Original V2.0's 2048-point time/spectral feature extractor.
        return bearing_features(x).mean(axis=0)
    quarters=np.array_split(x,4)
    return np.array([x.mean(),x.std(),np.ptp(x),quarters[-1].mean()-quarters[0].mean(),np.median(x)])


@lru_cache(maxsize=2)
def fit(device):
    """Separate independent simulated-record seeds; no user-supplied training."""
    labels=LABELS[device]
    def group(start,count):
        X=[]; Y=[]
        for k in range(len(labels)):
            for i in range(count):
                _, x=generate(device,k,start+k*100+i)
                X.append(feature(device,x)); Y.append(k)
        return np.array(X),np.array(Y)
    X,y=group(1000,20)
    Xt,yt=group(9000,8)
    model=RandomForestClassifier(n_estimators=48,max_depth=7,min_samples_leaf=2,n_jobs=1,random_state=42,class_weight='balanced')
    model.fit(X,y)
    pred=model.predict(Xt)
    result=dict(train_count=len(y),test_count=len(yt),labels=labels,matrix=confusion_matrix(yt,pred,labels=list(range(len(labels)))).tolist(),accuracy=float(accuracy_score(yt,pred)),macro_f1=float(f1_score(yt,pred,average='macro')),method='随机森林 · 48 棵树 · 按独立模拟记录划分训练与测试')
    return model,result


@lru_cache(maxsize=5)
def signal_tool(case):
    device, name, label=CASES[case]
    fs,x=generate(device,label,40000+list(CASES).index(case))
    if device=='bearing':
        # Genuine production signal-processing core, with spectral arrays bounded for the demo.
        a=regular(x,fs,0,256)
        return dict(case=name,fs=fs,points=len(x),unit='g（模拟）',stats=a['stats'],wave=a['wave'],fft=a['fft'],envelope=a['envelope'],resolution=a['resolution'])
    # This teaching record is explicitly uniformly sampled. No assertion about marine raw timestamps.
    f,p=spectrum(x,fs)
    return dict(case=name,fs=fs,points=len(x),unit='Pa（模拟）',stats=metrics(x),wave={'x':(np.arange(len(x))/fs).tolist(),'y':x.tolist()},fft={'x':f.tolist(),'y':p.tolist(),'peaks':peaks(f,p)},envelope=None,resolution=fs/len(x))


@lru_cache(maxsize=5)
def model_tool(case):
    device,name,label=CASES[case]
    model, evaluation=fit(device)
    _,x=generate(device,label,40000+list(CASES).index(case))
    values=feature(device,x).reshape(1,-1)
    prediction=int(model.predict(values)[0]); scores=model.predict_proba(values)[0]
    return dict(case=name,prediction=LABELS[device][prediction],simulated_label=LABELS[device][label],scores=[{'label':v,'vote':float(p)} for v,p in zip(LABELS[device],scores)],evaluation=evaluation)


def tokens(text):
    for w in re.findall(r'[a-z0-9]{2,}|[\u4e00-\u9fff]+',text.lower()):
        if w.isascii(): yield w
        else:
            for i in range(len(w)-1): yield w[i:i+2]


@lru_cache(maxsize=1)
def index():
    vectorizer=TfidfVectorizer(analyzer=tokens,sublinear_tf=True,dtype=np.float32)
    matrix=vectorizer.fit_transform(title+' '+text for _,title,text in NOTES)
    return vectorizer,matrix


def search_tool(question):
    vec,mat=index()
    values=(mat@vec.transform([question]).T).toarray().ravel()
    return [dict(id=NOTES[i][0],title=NOTES[i][1],text=NOTES[i][2],score=float(values[i])) for i in np.argsort(-values)[:3] if values[i]>.015]


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def run_task(case,scope,question):
    device,name,_=CASES[case]
    if not question.strip():
        question=('轴承 内圈 外圈 振动 包络谱' if device=='bearing' else '柴油机 进气 压差 多变量')
    question=question.strip()
    result={'case':case,'case_name':name,'question':question,'scope':scope,'source':'模拟记录 · 实时工具计算','steps':[]}
    def call(kind,why,fn):
        start=perf_counter(); data=fn()
        result['steps'].append({'tool':kind,'reason':why,'sha256':digest(data),'ms':round((perf_counter()-start)*1000,2)})
        result[kind]=data
        return data
    if scope in ('all','signal'):
        signal=call('signal','先获取可计算的时域、频域观测。',lambda:signal_tool(case))
    if scope in ('all','model'):
        call('model','利用独立模拟训练记录建立分类器，补充定量预测。' if scope=='all' else '仅运行模型诊断。',lambda:model_tool(case))
    if scope in ('all','retrieval'):
        enriched=question
        if scope=='all':
            enriched+=' '+('轴承 包络谱 振动' if device=='bearing' else '柴油机 进气 压差')+' '+result['model']['prediction']
        call('retrieval','根据任务及前序模型结论检索原创知识卡；不让大模型编造引用。' if scope=='all' else '按用户问题进行 TF-IDF 检索。',lambda:search_tool(enriched))
    result['boundary']='此任务使用演示模拟数据、轻量随机森林及原创知识卡。不是现场诊断、公开数据集复现实验或 DeepSeek 在线问答。投票比例不是校准置信度。'
    return result


@lru_cache(maxsize=1)
def historical():
    # Only already-committed aggregate result fields. Neither input recordings nor private archives shipped.
    a=json.loads((ROOT.parent/'cwru_lab/benchmark.json').read_text('utf8'))
    b=json.loads((ROOT.parent/'diesel_lab/metrics.json').read_text('utf8'))
    t=b['total']
    return {'bearing':{'records':len(a['files']),'mean_accuracy':a['mean'],'macro_f1':a['macro'],'folds':len(a['results'])},'diesel':{'records':len(b['rows']),'recall':t['tp']/(t['tp']+t['fn']),'false_positive':t['fp']/(t['fp']+t['tn']),'points':sum(t.values())},'note':'V2.0 已提交的历史公开数据基线摘要；非当前演示实时计算，不代表现场性能。'}


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')


@app.get('/healthz')
def health():
    return {'status':'ok','version':'2.0','mode':'public-demo','online_llm':False,'private_storage':False}


@app.get('/api/history')
def history():
    return historical()


@app.get('/api/run')
def run(case:Case='bearing-inner',scope:Scope='all',question:str=Query('',max_length=120)):
    if not LOCK.acquire(blocking=False):
        raise HTTPException(429,'演示服务正在处理任务，请稍后再试。')
    try:
        return run_task(case,scope,question)
    finally:
        LOCK.release()


if __name__=='__main__':
    import uvicorn
    port=int(os.environ.get('PORT','10000'))
    uvicorn.run(app,host='0.0.0.0',port=port,workers=1,limit_concurrency=16,timeout_keep_alive=5,access_log=False)
