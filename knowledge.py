import json, re, os, unicodedata, hashlib, threading
from pathlib import Path
from collections import Counter
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parent/'private'
ROOT.mkdir(exist_ok=True)
LOCK=threading.Lock()
terms="""轴承|bearing|bearings
柴油机|diesel engine|diesel engines
内圈|inner race|inner ring|bpfi
外圈|outer race|outer ring|bpfo
滚动体|rolling element|ball fault|bsf
保持架|cage|ftf
包络|envelope|enveloping
包络谱|envelope spectrum
振动|vibration
微弱故障|弱故障|weak signatures|weak signature
多元统计|多变量统计|multivariate statistics
失火|缺火|断火|misfire|misfiring
喷油器|injector
气缸|cylinder
小样本|few shot
剩余寿命|剩余使用寿命|rul|remaining useful life
健康因子|health indicator
动态增强|dynamic augmentation
变分模态分解|vmd|variational mode decomposition
卷积神经网络|cnn|convolutional neural network
极限梯度提升|xgboost|extreme gradient boosting
凯斯西储|cwru|case western reserve
频谱|spectrum
脉冲|impulse
峭度|kurtosis
时频|time-frequency
预测与健康管理|phm|prognostics and health management"""
groups=[line.split('|') for line in terms.splitlines()]
titles=['柴油机 PHM 技术综述','柴油机优化 VMD 与改进 CNN','柴油机失火与 XGBoost','柴油机多元统计与微弱故障','滚动轴承智能监测综述','轴承包络分析教程','CWRU 轴承诊断基准','SDP-DenseNet 轴承诊断','可变形卷积与剩余寿命预测','轴承全寿命动态增强监测']

def clean(t):
    t=unicodedata.normalize('NFKC',t).replace('\xad','')
    t=re.sub(r'(?<=[a-z])-\s*\n\s*(?=[a-z])','',t)
    t=re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])','',t)
    for word in ['DenseNet','SDP','CNN','RUL','ADRN','CWT']:
        t=re.sub(r'(?<![a-zA-Z])'+r'\s*'.join(word)+r'(?![a-zA-Z])',word,t,flags=re.I)
    return ' '.join(t.split())

def tokens(t):
    for w in re.findall(r'[a-z0-9]{2,}|[\u4e00-\u9fff]+',t.lower()):
        if w.isascii():
            if w not in 'the and to for from are with that this on is in of as by an at or it be was were'.split(): yield w
        else:
            for i in range(len(w)-1): yield w[i:i+2]

def chunks(t):
    while len(t)>820:
        end=max(t.rfind(c,510,820) for c in ['。','. ','；','; ','！','？'])
        end=end+1 if end>=510 else 820
        yield t[:end]
        t=t[end-110:]
    if t: yield t

def documents():
    for path in sorted(ROOT.glob('doc*.json')):
        d=json.loads(path.read_text('utf8'))
        d['title']=titles[int(path.stem[3:])] if re.fullmatch('doc[0-9]',path.stem) else d['name']
        yield d

class Index:
    def __init__(self):
        docs=list(documents())
        sig=hashlib.sha256(Path(__file__).read_bytes()+json.dumps(docs).encode()).hexdigest()
        self.files=[dict(name=d['name'],title=d['title'],kind=d['kind'],pages=len(d['pages'])) for d in docs]
        self.rows=[]
        for i,d in enumerate(docs):
            for page,t in enumerate(d['pages'],1):
                for chunk in chunks(clean(t)):
                    self.rows.append((i,page,chunk))
        cache=ROOT/'vectors.npz'
        if cache.exists():
            with np.load(cache,allow_pickle=False) as z:
                if str(z['sig'])==sig:
                    self.vocab=json.loads(str(z['vocab']))
                    self.idf,self.basis,self.dense=z['idf'],z['basis'],z['dense']
                    self.x=sparse.csr_matrix((z['data'],z['indices'],z['indptr']),shape=(len(self.rows),len(self.vocab)))
                    return
        if not self.rows or not any(any(tokens(row[2])) for row in self.rows):
            self.rows=[]
            self.vocab={};self.idf=np.empty(0,dtype=np.float32)
            self.x=sparse.csr_matrix((len(self.rows),0),dtype=np.float32)
            self.basis=np.empty((1,0),dtype=np.float32);self.dense=np.zeros((len(self.rows),1),dtype=np.float32)
            return
        vec=TfidfVectorizer(analyzer=tokens,sublinear_tf=True,dtype=np.float32)
        self.x=vec.fit_transform([r[2] for r in self.rows]).tocsr()
        self.vocab,self.idf=vec.vocabulary_,vec.idf_
        if min(self.x.shape)<2:
            self.basis=np.ones((1,self.x.shape[1]),dtype=np.float32)/np.sqrt(self.x.shape[1])
            self.dense=normalize(self.x@self.basis.T)
        else:
            with threadpool_limits(limits=2):
                model=TruncatedSVD(n_components=min(96,min(self.x.shape)),random_state=7)
                self.dense=normalize(model.fit_transform(self.x))
                self.basis=model.components_
        np.savez_compressed(ROOT/'temp.npz',sig=sig,vocab=json.dumps(self.vocab,default=int),idf=self.idf,basis=self.basis,dense=self.dense,data=self.x.data,indices=self.x.indices,indptr=self.x.indptr)
        (ROOT/'temp.npz').replace(cache)
        (ROOT/'chunks.json').write_text(json.dumps([(docs[i]['name'],p,t) for i,p,t in self.rows],ensure_ascii=False),'utf8')

    def search(self,q,kind='全部'):
        q=clean(q).lower()
        match=[g for g in groups if any((w in q if not w.isascii() else re.search(r'\b'+re.escape(w)+r'\b',q)) for w in g)]
        counter=Counter(tokens(q+' '+' '.join(w for g in match for w in g)))
        v=np.zeros(len(self.vocab),np.float32)
        for w,n in counter.items():
            if w in self.vocab:
                k=self.vocab[w]
                v[k]=min(6,self.idf[k])*(1+np.log(n))
        if not v.any():return []
        v/=np.linalg.norm(v)
        lexical=self.x@v
        latent=self.dense@normalize((self.basis@v)[None,:])[0]
        ranked=[]
        for i,(doc,page,t) in enumerate(self.rows):
            info=self.files[doc]
            if kind!='全部' and info['kind']!=kind: continue
            if lexical[i]<.018: continue
            hit=[g[0] for g in match if any(w in t.lower() for w in g)]
            if match and not hit: continue
            score=.52*lexical[i]+.18*latent[i]+.30*len(hit)/max(1,len(match))
            ranked.append((score,doc,page,t,hit))
        out=[]; seen=set(); counts=Counter()
        for score,doc,page,t,hit in sorted(ranked,reverse=True):
            if (doc,page) in seen or counts[doc]>=2:continue
            seen.add((doc,page)); counts[doc]+=1
            out.append(dict(**self.files[doc],page=page,text=t,terms=hit))
            if len(out)==5:break
        return out

index=Index()

def ingest(name,pages,kind):
    global index
    digest=hashlib.sha256(json.dumps(pages).encode()).hexdigest()
    with LOCK:
        if any(d['name']==name or d['pages']==pages for d in documents()):raise ValueError('重复文件')
        dest=ROOT/('doc_'+digest+'.json')
        dest.write_text(json.dumps(dict(name=name,kind=kind,pages=pages),ensure_ascii=False),'utf8')
        try:index=Index()
        except Exception:
            dest.unlink()
            raise

