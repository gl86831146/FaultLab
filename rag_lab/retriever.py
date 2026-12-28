"""Candidate bilingual local retrieval: BM25 + latent matching + concept reranking."""
import re,math,hashlib,json,threading
from collections import Counter
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.preprocessing import normalize
import knowledge as kb

ROOT=Path(__file__).resolve().parents[1]
POLICY=ROOT/'private/rag_active.json'
VERSION='hybrid-bm25-concepts-v1'
BASE='legacy-tfidf-lsa-v1'
LOCK=threading.RLock()
_CACHE=None
# Domain terminology, independent of evaluation judgments.
EXTRA="""主成分分析|pca|principal component analysis
霍特林|hotelling|t2 statistic|t squared
平方预测误差|spe|squared prediction error|q statistic
核密度估计|kde|kernel density estimation
控制限|control limit|ucl|threshold
相关性|correlation|correlated
压缩感知|compressed sensing|compressive sensing
时频重分配|time frequency reassignment|reassignment
同步挤压|synchrosqueezing|synchrosqueezed|synchrosqueezing transform
短时傅里叶变换|stft|short time fourier transform
小波|wavelet
谱峭度|spectral kurtosis|kurtogram
希尔伯特|hilbert|hilbert transform
解调|demodulation|demodulate|demodulated
带通滤波|bandpass|band pass|band-pass filter
自回归|autoregression|autoregressive|ar model
特征频率|fault frequency|fault frequencies|characteristic frequency
边带|sideband|sidebands
转频|shaft frequency|shaft speed|rotational frequency
转速|speed|rpm
负载|load|motor load
采样率|sampling rate|sample rate|sampling frequency|khz
驱动端|drive end|drive-end
正常基线|normal baseline|healthy baseline|normal data
数据集|dataset|data set
故障诊断|fault diagnosis|fault diagnostics
异常检测|anomaly detection|fault detection
状态监测|condition monitoring|health monitoring
健康评估|health assessment|health evaluation
维护决策|maintenance decision|decision support|maintenance strategy
寿命预测|life prediction|lifetime prediction|life estimation
图像编码|image encoding|image representation
极坐标|polar coordinates|polar coordinate
对称点阵|对称点图|sdp|symmetrized dot pattern
密集连接|densenet|dense connection|densely connected
可变形卷积|deformable convolution
注意力|attention
退化|degradation|deterioration
全寿命|全寿命周期|full life cycle|whole life cycle
单调性|monotonicity|monotonic
趋势性|trendability
多尺度|multiscale|multi scale|multi-scale
消融实验|ablation study|ablation
卷积核|convolution kernel
池化|pooling
随机森林|random forest|rf
支持向量机|support vector machine|svm
类别不平衡|class imbalance|imbalanced data
参数优化|parameter optimization|parameter tuning
模态数|number of modes|mode number
惩罚因子|penalty factor|penalty parameter
重构|reconstruction
熵|entropy
噪声|noise
特征提取|feature extraction
实验台|test rig|test bench
温度|temperature
压力|pressure
传感器|sensor"""
BROAD={'轴承','柴油机','故障诊断','振动','数据集','状态监测','异常检测','噪声','特征提取','传感器'}
def concept_groups():
    out=[list(g) for g in kb.groups]
    for line in EXTRA.splitlines():
        g=line.split('|')
        if g[0] in {x[0] for x in out}:continue
        out.append(g)
    return out
GROUPS=concept_groups()
def normalized(t):return re.sub(r'[-–—]+',' ',kb.clean(t).lower())
def pattern(gs):
    pieces=[]
    for term in gs:
        term=normalized(term)
        pieces.append(re.escape(term) if any(ord(c)>127 for c in term) else r'(?<![a-z0-9])'+re.escape(term)+r'(?![a-z0-9])')
    return re.compile('|'.join(sorted(pieces,key=len,reverse=True)))
PATTERNS=[pattern(g) for g in GROUPS]
def checksum(idx):
    return hashlib.sha256(json.dumps({'files':idx.files,'rows':idx.rows},ensure_ascii=False,separators=(',',':')).encode('utf8')).hexdigest()
def reference_penalty(t):
    low=t.lower()
    # Citation-only chunks are not primary method evidence. Mixed text remains searchable.
    citations=len(re.findall(r'\[crossref\]|\[pubmed\]|\[doi\]|\[\s*\d+\s*\].{0,80}\[j\]|\bdoi\s*:',low))
    if re.search(r'\breferences\b|参考文献',low[:170]) and citations>=2:return .35
    if citations>=4:return .33
    if citations>=2:return .70
    if re.search(r'\b(?:references)\b|参考文献',low[:120]):return .75
    return 1.
class Hybrid:
    def __init__(self,idx):
        self.idx=idx;self.fingerprint=checksum(idx)
        texts=[normalized(row[2]) for row in idx.rows]
        if not idx.vocab:return
        self.vec=CountVectorizer(analyzer=kb.tokens,dtype=np.float32)
        counts=self.vec.fit_transform(texts).tocsr()
        n=len(texts);df=np.bincount(counts.indices,minlength=counts.shape[1])
        self.idf=np.log(1+(n-df+.5)/(df+.5))
        lengths=np.asarray(counts.sum(1)).ravel();avg=max(lengths.mean(),1);k1=1.3;b=.72
        self.bm=counts.copy()
        norm=k1*(1-b+b*lengths/avg)
        rows=np.repeat(np.arange(n),np.diff(counts.indptr))
        self.bm.data=(self.bm.data*(k1+1)/(self.bm.data+norm[rows])*self.idf[self.bm.indices]).astype(np.float32)
        if n==1:self.bm.data *= 1.5 / math.log(4/3)
        self.concepts=np.asarray([[bool(p.search(t)) for p in PATTERNS] for t in texts],dtype=np.float32)
        dfc=self.concepts.sum(0)
        self.concept_weight=np.clip(np.log((n+1)/(dfc+1))+.5,.5,3)
        self.concept_weight*=np.array([.18 if g[0] in BROAD else 1 for g in GROUPS])
        self.penalty=np.array([reference_penalty(t) for t in texts])
        self.kinds=np.array([idx.files[d]['kind'] for d,p,t in idx.rows])
    def search(self,q,kind='全部',top_k=5):
        if not self.idx.vocab:return []
        q=normalized(q[:500]);idx=self.idx
        matched=[i for i,p in enumerate(PATTERNS) if p.search(q)]
        # Keep original words strong; each concept contributes bounded expansion.
        counter=Counter(kb.tokens(q));weights={t:min(2,1+math.log(n)) for t,n in counter.items()}
        for i in matched:
            for token in set(kb.tokens(normalized(' '.join(GROUPS[i])))):
                weights[token]=max(weights.get(token,0),.18 if GROUPS[i][0] in BROAD else .55)
        qv=np.zeros(len(self.vec.vocabulary_),np.float32)
        for t,w in weights.items():
            pos=self.vec.vocabulary_.get(t)
            if pos is not None:qv[pos]=w
        if not qv.any():return []
        scope=np.ones(len(idx.rows),bool) if kind=='全部' else self.kinds==kind
        raw=self.bm@qv
        lexmax=float(raw[scope].max()) if scope.any() else 0
        if lexmax<=0:return []
        # Original TF-IDF / LSA space, with bilingual weighted vocabulary.
        v=np.zeros(len(idx.vocab),np.float32)
        for t,w in weights.items():
            pos=idx.vocab.get(t)
            if pos is not None:v[pos]=w*min(6,idx.idf[pos])
        if not v.any():return []
        v/=max(np.linalg.norm(v),1e-10)
        cosine=idx.x@v;latent=np.maximum(0,idx.dense@normalize((idx.basis@v)[None,:])[0])
        if matched:
            importance=self.concept_weight[matched]
            coverage=self.concepts[:,matched]@importance/max(float(importance.sum()),1e-10)
        else:coverage=np.zeros(len(idx.rows))
        score=(.53*(raw/lexmax)+.18*cosine+.10*latent+.19*coverage)*self.penalty
        # Require genuine lexical overlap, not latent similarity alone.
        eligible=scope&(cosine>.018)&(raw>=max(1.5,lexmax*.055))
        if matched:eligible&=(self.concepts[:,matched].sum(1)>0)
        ranked=sorted(np.flatnonzero(eligible),key=lambda i:(float(score[i]),-int(i)),reverse=True)
        out=[];seen=set();counts=Counter()
        for i in ranked:
            d,p,t=idx.rows[i]
            if (d,p) in seen or counts[d]>=2:continue
            seen.add((d,p));counts[d]+=1
            out.append(dict(**idx.files[d],page=p,text=t,terms=[GROUPS[j][0] for j in matched if self.concepts[i,j]],rank_score=round(float(score[i]),6),retriever=VERSION))
            if len(out)>=top_k:break
        return out
def engine(idx=None):
    global _CACHE
    idx=idx or kb.index
    with LOCK:
        if _CACHE is None or _CACHE.idx is not idx:_CACHE=Hybrid(idx)
        return _CACHE
def active(idx=None):
    e=engine(idx)
    try:
        p=json.loads(POLICY.read_text('utf8'))
        if p['method']==VERSION and p['library_sha256']==e.fingerprint and p.get('candidate_code_sha256')==hashlib.sha256(Path(__file__).read_bytes()).hexdigest():return VERSION
    except (OSError,ValueError,KeyError,TypeError):pass
    return BASE
def search(q,kind='全部',strategy='active',idx=None):
    idx=idx or kb.index
    method=active(idx) if strategy=='active' else strategy
    if method in ('legacy',BASE):
        return [dict(h,retriever=BASE) for h in idx.search(q[:500],kind)]
    if method in ('hybrid',VERSION):
        return engine(idx).search(q,kind)
    raise ValueError('未知检索方案。')
