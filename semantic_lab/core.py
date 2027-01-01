"""Offline multilingual E5 embeddings + exact vector index + cross-encoder reranking."""
from collections import Counter
from pathlib import Path
from threading import RLock,Lock
from importlib import util
import sys,os,time
from uuid import uuid4
import numpy as np
import knowledge as kb
from rag_lab import retriever as r,rerank as lexical
from . import models as m

VERSION='e5-rrf-crossencoder-v1'
INDEX=m.ASSETS/'index.npz'
DIM=384
BATCH=8
TOKEN_LIMIT=512
VECTOR_DEPTH=15
TOP_K=5
# Experimental conservative gates, not calibrated probabilities. Compare on negative controls.
MIN_COS=.75
MIN_CROSS=0.
LOCK=RLock()
BUILD_LOCK=Lock()
_INFERENCE=RLock()
_SESSIONS={}
_CACHE=None
def runtime_available():
    path=str(m.RUNTIME)
    if m.RUNTIME.is_dir() and path not in sys.path:sys.path.append(path)
    return all(util.find_spec(x) is not None for x in ('onnxruntime','tokenizers','faiss'))
def fingerprint(idx):
    return r.checksum(idx)
def key(idx):
    return f'{VERSION}:{m.SIGNATURE}:{TOKEN_LIMIT}:{fingerprint(idx)}'
def _session(name):
    with LOCK:
        if name in _SESSIONS:return _SESSIONS[name]
        if not runtime_available():raise ValueError('尚未安装语义检索运行依赖，请运行 scripts/windows/SetupSemantic.cmd。')
        m.verify(name)
        import onnxruntime as ort
        from tokenizers import Tokenizer
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
        opts.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        paths=m.model_paths(name)
        tok=Tokenizer.from_file(str(paths['tokenizer.json']))
        pad=tok.token_to_id('<pad>')
        if pad is None:raise ValueError('模型分词器未定义填充符。')
        tok.enable_padding(pad_id=pad,pad_token='<pad>')
        tok.enable_truncation(max_length=TOKEN_LIMIT,strategy='longest_first')
        sess=ort.InferenceSession(str(paths['model.onnx']),sess_options=opts,providers=['CPUExecutionProvider'])
        _SESSIONS[name]=(tok,sess)
        return tok,sess
def _forward(name,texts):
    # Tokenizers and inference are shared only within this serialized local call.
    with _INFERENCE:
        tok,sess=_session(name)
        enc=tok.encode_batch(texts,add_special_tokens=True)
        feed={'input_ids':np.asarray([x.ids for x in enc],dtype=np.int64),
              'attention_mask':np.asarray([x.attention_mask for x in enc],dtype=np.int64),
              'token_type_ids':np.asarray([x.type_ids for x in enc],dtype=np.int64)}
        inputs={item.name:feed[item.name] for item in sess.get_inputs()}
        names=[o.name for o in sess.get_outputs()]
        preferred='last_hidden_state' if name=='embed' else 'logits'
        output=sess.run([preferred] if preferred in names else [names[0]],inputs)[0]
        return np.asarray(output,dtype=np.float32),feed['attention_mask']
def encode(texts,prefix,progress=None):
    if not texts:return np.empty((0,DIM),dtype=np.float32)
    if prefix not in ('query: ','passage: '):raise ValueError('invalid embedding prefix')
    vectors=[]
    for start in range(0,len(texts),BATCH):
        out,mask=_forward('embed',[prefix+t for t in texts[start:start+BATCH]])
        if out.ndim!=3 or out.shape[:2]!=mask.shape or out.shape[2]!=DIM:
            raise ValueError('Embedding 模型输出维度异常。')
        pooled=(out*mask[...,None]).sum(axis=1)/np.maximum(mask.sum(axis=1,keepdims=True),1)
        norm=np.linalg.norm(pooled,axis=1,keepdims=True)
        if not np.isfinite(pooled).all() or np.any(norm<=1e-8):raise ValueError('Embedding 向量异常。')
        vectors.append(np.asarray(pooled/norm,dtype=np.float32))
        if progress:progress(min(start+BATCH,len(texts)),len(texts))
    return np.ascontiguousarray(np.concatenate(vectors),dtype=np.float32)
def cross_scores(q,texts):
    results=[]
    for start in range(0,len(texts),BATCH):
        pairs=[(q,t) for t in texts[start:start+BATCH]]
        logits,_=_forward('rerank',pairs)
        if logits.shape not in ((len(pairs),1),(len(pairs),)):raise ValueError('Reranker 输出维度异常。')
        results.extend(logits.reshape(-1).tolist())
    scores=np.asarray(results,dtype=np.float32)
    if len(scores)!=len(texts) or not np.isfinite(scores).all():raise ValueError('Reranker 输出异常。')
    return scores
def _validate(v,rows):
    if v.dtype!=np.float32 or v.shape!=(rows,DIM) or not np.isfinite(v).all():
        raise ValueError('语义向量索引无效，请重建。')
    if rows and not np.allclose(np.linalg.norm(v,axis=1),1.,atol=1e-4):
        raise ValueError('语义向量未归一化，请重建。')
    return np.ascontiguousarray(v)
def build(idx=None,progress=None):
    global _CACHE
    live=idx is None
    idx=idx if idx is not None else kb.index
    if not idx.rows:raise ValueError('文献库为空，请先导入资料。')
    if not m.present() or not runtime_available():raise ValueError('请先运行 scripts/windows/SetupSemantic.cmd，安装本地模型。')
    if not BUILD_LOCK.acquire(False):raise ValueError('语义索引正在构建。')
    tmp=None
    try:
        version=key(idx)
        vectors=_validate(encode([str(t) for _,_,t in idx.rows],'passage: ',progress),len(idx.rows))
        # Validate the second model before declaring the index usable.
        cross_scores('bearing fault',['bearing fault diagnosis'])
        INDEX.parent.mkdir(parents=True,exist_ok=True)
        tmp=INDEX.with_name(INDEX.name+'.'+uuid4().hex+'.building')
        with tmp.open('wb') as f:np.savez_compressed(f,signature=version,vectors=vectors)
        if key(kb.index if live else idx)!=version:
            raise ValueError('文献库内容在构建期间发生变化，请重新构建。')
        os.replace(tmp,INDEX)
        with LOCK:_CACHE=None
        return {'chunks':len(idx.rows),'dimension':DIM,'library_sha256':fingerprint(idx),'model_signature':m.SIGNATURE}
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
        BUILD_LOCK.release()
def _index(idx):
    """Load immutable corpus-aligned vectors. FAISS IndexFlatIP is exact, not ANN."""
    global _CACHE
    if not INDEX.is_file():raise ValueError('尚未建立语义索引，请运行 scripts/windows/SetupSemantic.cmd 或重建索引。')
    if not runtime_available() or not m.present():raise ValueError('语义模型或运行依赖尚未安装。')
    st=INDEX.stat();cachekey=(key(idx),st.st_mtime_ns,st.st_size)
    with LOCK:
        if _CACHE is not None and _CACHE[0]==cachekey:return _CACHE[1],_CACHE[2]
        with np.load(INDEX,allow_pickle=False) as z:
            if str(z['signature'])!=cachekey[0]:raise ValueError('文献库已更新，语义索引已过期，请重建。')
            vec=_validate(z['vectors'],len(idx.rows))
        import faiss
        faiss.omp_set_num_threads(2)
        flat=faiss.IndexFlatIP(DIM);flat.add(vec)
        _CACHE=(cachekey,vec,flat)
        return vec,flat
def status(idx=None):
    idx=idx if idx is not None else kb.index
    installed=m.present() and runtime_available()
    state={'installed':bool(installed),'ready':False,'building':BUILD_LOCK.locked(),
           'chunks':len(idx.rows),'dimension':DIM,'version':VERSION,
           'embedding_model':m.MODELS['embed']['repo'],'reranker_model':m.MODELS['rerank']['repo'],
           'library_sha256':fingerprint(idx),'index_backend':'FAISS IndexFlatIP'}
    if not installed:state['message']='尚未安装本地模型。运行 scripts/windows/SetupSemantic.cmd 后再使用。'
    else:
        try:
            _index(idx);state.update(ready=True,message='语义索引已就绪。文献变化后需重建。')
        except (OSError,ValueError,KeyError,ImportError,RuntimeError) as e:state['message']='语义索引未就绪或已过期，请重建。'
    return state
def search(q,kind='全部',idx=None):
    idx=idx if idx is not None else kb.index
    if not q.strip() or not idx.rows:return []
    vec,flat=_index(idx)
    q=q.strip()[:500]
    query=encode([q],'query: ')
    # All rows are only about 1k in the bundled corpus; apply scope before choosing top pages.
    scores,ids=flat.search(query,len(idx.rows))
    scores,ids=scores[0],ids[0]
    base=lexical.search(q,kind,idx)
    by_page={(idx.files[d]['name'],p):[] for d,p,_ in idx.rows}
    for i,(d,p,t) in enumerate(idx.rows):by_page[idx.files[d]['name'],p].append(i)
    candidates={}
    page_seen=set()
    for rank,(i,sim) in enumerate(zip(ids,scores),1):
        if i<0:continue
        d,p,t=idx.rows[int(i)];info=idx.files[d]
        if kind!='全部' and info['kind']!=kind:continue
        if r.reference_penalty(t)<.7:continue
        page=(info['name'],p)
        if page in page_seen:continue
        page_seen.add(page)
        candidates[int(i)]={'dense_rank':len(page_seen),'cosine':float(sim),'lex_rank':None}
        if len(page_seen)>=VECTOR_DEPTH:break
    for rank,h in enumerate(base,1):
        rows=by_page.get((h['name'],h['page']),[])
        if not rows:continue
        i=next((i for i in rows if idx.rows[i][2]==h['text']),None)
        if i is None:i=max(rows,key=lambda j:float(vec[j]@query[0]))
        c=candidates.setdefault(i,{'dense_rank':None,'cosine':float(vec[i]@query[0]),'lex_rank':None})
        c['lex_rank']=rank
    if not candidates:return []
    selected=list(candidates)
    cross=cross_scores(q,[idx.rows[i][2] for i in selected])
    # Rank fusion is scale-independent; raw cosine/logits remain visible, not probabilities.
    cross_rank={i:rank for rank,i in enumerate(sorted(range(len(selected)),key=lambda j:(-float(cross[j]),selected[j])),1)}
    out=[]
    for j,i in enumerate(selected):
        c=candidates[i];logit=float(cross[j])
        if c['lex_rank'] is None and (c['cosine']<MIN_COS or logit<MIN_CROSS):continue
        d,p,t=idx.rows[i]
        if kind!='全部' and idx.files[d]['kind']!=kind:continue
        ranks={'cross_encoder':cross_rank[j]}
        if c['dense_rank'] is not None:ranks['embedding']=c['dense_rank']
        if c['lex_rank'] is not None:ranks['fusion']=c['lex_rank']
        score=sum(w/(20+ranks[k]) for k,w in [('cross_encoder',.50),('embedding',.30),('fusion',.20)] if k in ranks)
        score*=r.reference_penalty(t)
        out.append((score,i,dict(**idx.files[d],page=p,text=t,retriever=VERSION,
          ranks=ranks,rank_score=round(score,6),semantic_cosine=round(c['cosine'],6),
          reranker_logit=round(logit,6),terms=[])))
    result=[];seen=set();count=Counter()
    for score,i,h in sorted(out,key=lambda x:(-x[0],x[1])):
        page=(h['name'],h['page'])
        if page in seen or count[h['name']]>=3:continue
        seen.add(page);count[h['name']]+=1;result.append(h)
        if len(result)>=TOP_K:break
    return result
