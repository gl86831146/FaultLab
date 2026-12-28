"""Versioned page-label retrieval evaluation. No DeepSeek calls."""
from pathlib import Path
from datetime import datetime,timezone
from uuid import UUID,uuid4
from hashlib import sha256
from threading import RLock
import json,os,time
import knowledge as kb
from . import retriever as r
from . import rerank
from .benchmark import CASES,NEGATIVE
ROOT=r.ROOT
DIR=ROOT/'private/rag_evaluations'
LOCK=RLock()
MAX_RUNS=100
GOLD=Path(__file__).with_name('gold_sources.json')
SUITE_VERSION='page-judgments-v1'
def json_hash(x):return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')).hexdigest()
def file_hash(p):return sha256(p.read_bytes()).hexdigest()
def suite(idx):
    sources=json.loads(GOLD.read_text('utf8'));by_name={d['name']:d for d in idx.files}
    for s in sources:
        p=ROOT/'private'/s['file']
        if not p.is_file() or file_hash(p)!=s['sha256'] or s['name'] not in by_name or by_name[s['name']]['pages']!=s['pages']:
            raise ValueError('原评估资料内容或页码已变更；必须重新标注参考答案，不能继续使用旧评估集。')
    cases=[]
    for key,group,kind,q,targets,note in CASES+NEGATIVE:
        gold=[]
        for n,pages in targets:
            d=sources[n];info=by_name[d['name']]
            for page in pages:
                if not 1<=page<=info['pages'] or info['kind']!=kind:raise ValueError('评估集页码或类别有误。')
                gold.append({'name':info['name'],'title':info['title'],'page':page})
        cases.append({'id':key,'split':group,'kind':kind,'query':q,'gold':gold,'reason':note})
    return cases,sources
def brief_hits(hits,gold):
    return [{'name':h['name'],'title':h['title'],'page':h['page'],'kind':h['kind'],'text':h['text'][:360],
             'known_relevant':(h['name'],h['page']) in gold,'terms':h.get('terms',[]),'ranks':h.get('ranks',{}),'rank_score':h.get('rank_score')} for h in hits]
def evaluate(idx=None):
    idx=idx or kb.index;cases,sources=suite(idx);engine=r.engine(idx);rows=[]
    for c in cases:
        gold={(g['name'],g['page']) for g in c['gold']};gold_doc={n for n,p in gold};result={}
        for method in ('legacy','hybrid','fusion'):
            start=time.perf_counter();hits=rerank.search(c['query'],c['kind'],idx) if method=='fusion' else r.search(c['query'],c['kind'],method,idx)
            rank=next((i+1 for i,h in enumerate(hits) if (h['name'],h['page']) in gold),None)
            found={(h['name'],h['page']) for h in hits}&gold
            result[method]={'hits':brief_hits(hits,gold),'first_rank':rank,'hit1':rank==1 if gold else None,'hit5':rank is not None if gold else None,
                            'rr':1/rank if rank else 0 if gold else None,'known_page_recall':len(found)/len(gold) if gold else None,
                            'doc_hit5':any(h['name'] in gold_doc for h in hits) if gold else None,'returned':len(hits),
                            'seconds':round(time.perf_counter()-start,5)}
        rows.append({**c,'results':result})
    metrics={}
    for group in ('dev','test','negative'):
        g=[row for row in rows if row['split']==group];metrics[group]={}
        for method in ('legacy','hybrid','fusion'):
            xs=[a['results'][method] for a in g];n=len(xs)
            v={'n':n,'seconds_mean':sum(x['seconds'] for x in xs)/n}
            if group=='negative':v.update({'no_hit_count':sum(x['returned']==0 for x in xs),'any_hit_count':sum(x['returned']>0 for x in xs)})
            else:v.update({'hit1':sum(x['hit1'] for x in xs)/n,'hit5':sum(x['hit5'] for x in xs)/n,'hit5_count':sum(x['hit5'] for x in xs),
                          'mrr5':sum(x['rr'] for x in xs)/n,'known_page_recall5':sum(x['known_page_recall'] for x in xs)/n,'doc_hit5':sum(x['doc_hit5'] for x in xs)/n})
            metrics[group][method]=v
    a,b=metrics['test']['legacy'],metrics['test']['hybrid']
    da,db=metrics['dev']['legacy'],metrics['dev']['hybrid']
    eligible=(b['hit5']>a['hit5'] and b['mrr5']>a['mrr5'] and b['known_page_recall5']>=a['known_page_recall5'] and db['hit5']>=da['hit5'] and db['mrr5']>=da['mrr5'] and metrics['negative']['hybrid']['no_hit_count']>=metrics['negative']['legacy']['no_hit_count'])
    return {'schema':1,'id':str(uuid4()),'created':datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),'suite_version':SUITE_VERSION,
            'suite_sha256':json_hash(cases),'library_sha256':engine.fingerprint,'files':len(idx.files),'chunks':len(idx.rows),'gold_sources':sources,
            'methods':{'legacy':r.BASE,'hybrid':r.VERSION,'fusion':rerank.VERSION},'fusion_code_sha256':file_hash(Path(rerank.__file__)),'candidate_code_sha256':file_hash(Path(r.__file__)),'metrics':metrics,'cases':rows,'eligible':bool(eligible),
            'limitations':'本地小规模人工页码标注，不是穷尽相关性标注。命中页不一定代表命中段落回答了问题；未标注页也可能相关。留出问题不是外部独立语料，库外对照仅检查是否返回文本，不能证明拒答或生成质量。'}
def path(run_id):
    if str(UUID(run_id))!=run_id:raise ValueError('无效评估编号。')
    return DIR/(run_id+'.json')
def save(x):
    with LOCK:
        DIR.mkdir(parents=True,exist_ok=True)
        if sum(1 for _ in DIR.glob('*.json'))>=MAX_RUNS:raise ValueError('检索评估归档已达 100 份。')
        p=path(x['id']);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),'utf8');os.replace(tmp,p)
    return x
def load(run_id):
    p=path(run_id)
    if not p.is_file():raise FileNotFoundError('评估记录不存在。')
    return json.loads(p.read_text('utf8'))
def history():
    with LOCK:
        if not DIR.exists():return []
        out=[]
        for p in sorted(DIR.glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True):
            try:
                x=load(p.stem);out.append({k:x[k] for k in ('id','created','library_sha256','files','chunks','metrics','eligible')})
            except (OSError,ValueError,KeyError):continue
        return out
def set_active(method,run_id=''):
    if method=='hybrid':
        x=load(run_id)
        if (not x['eligible'] or x['library_sha256']!=r.engine().fingerprint or x['candidate_code_sha256']!=file_hash(Path(r.__file__)) or x['methods']['hybrid']!=r.VERSION):
            raise ValueError('仅允许启用通过当前语料检验的候选检索；请重新评估。')
        item={'method':r.VERSION,'library_sha256':x['library_sha256'],'evaluation_id':x['id'],'candidate_code_sha256':x['candidate_code_sha256']}
    elif method=='legacy':
        item={'method':r.BASE,'library_sha256':r.engine().fingerprint,'evaluation_id':None}
    else:raise ValueError('未知检索方案。')
    with LOCK:
        p=r.POLICY;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(item,ensure_ascii=False),'utf8');os.replace(tmp,p)
    return status()
def status():
    e=r.engine();return {'active':r.active(),'library_sha256':e.fingerprint,'files':len(e.idx.files),'chunks':len(e.idx.rows),'legacy':r.BASE,'hybrid':r.VERSION}
