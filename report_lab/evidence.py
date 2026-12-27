"""Research report verification against saved workflow evidence."""
import math
from pathlib import Path
from fastapi import HTTPException
from workflow_lab import router as w
from signal_lab import router as signal_tool

def get_record(run_id):
    with w.LOCK:
        return w.visible_record(w.load(run_id))

def verified_step(r,k):
    s=next((s for s in r['steps'] if s['tool']==k),None)
    if not s:return None,'not_run'
    if s['state']!='done':return s,s['state']
    try:
        if w.digest(s['output'])!=s['summary_sha256']:return s,'mismatch'
    except (ValueError,KeyError,TypeError):return s,'mismatch'
    return s,'verified'

def source_match(r):
    """Never use an archive-supplied path to open a file."""
    sid=r['source']['id'];kind=r['source']['kind'];old=r['manifest']['source']
    try:
        if kind=='bearing' and sid.startswith('cwru-'):
            n=int(sid[5:])
            if n not in signal_tool.CODES:return False
            p=signal_tool.bearing_path(n)
            return p.is_file() and w.hashfile(p)==old['sha256'] and p.relative_to(w.ROOT).as_posix()==old['path']
        if kind=='diesel' and sid.startswith('marine-'):
            n=int(sid[7:]);files=signal_tool.marine_files()
            if not 0<=n<len(files):return False
            p=w.ROOT/'diesel_lab/marine.zip'
            return p.is_file() and w.hashfile(p)==old['sha256'] and files[n][0]==old['zip_member']
    except (ValueError,IndexError,KeyError,OSError,TypeError):pass
    return False

def replay_signal(r):
    s,state=verified_step(r,'signal')
    if state!='verified':return None,state
    if not source_match(r):return None,'source_changed'
    try:
        p=s['input'];ch=r['channel']['id']
        expected={'source','channel','start','count','window','vmd','k','alpha','lo','hi'}
        if set(p)!=expected or p['source']!=r['source']['id'] or p['channel']!=ch or p['vmd']!=r['vmd']:
            return None,'input_mismatch'
        # Bound replay; only approved public record/source parameters are accepted.
        if not 0<=p['start']<=2000000 or not 64<=p['count']<=65536:return None,'input_mismatch'
        full=signal_tool.analyze(**p,fs=0,file=None,x_local='1')
        if w.digest(full)!=s['result_sha256'] or w.digest(w.compact('signal',full))!=s['summary_sha256']:
            return None,'result_changed'
        return full,'verified'
    except (ValueError,TypeError,KeyError,HTTPException,OSError,IndexError):return None,'replay_failed'

def metric(o,name):
    return next((v for k,v in o.get('stats',[]) if k==name),None)

def ratio(n,d):return n/d if d else None

def summaries(r):
    s,ss=verified_step(r,'signal');m,ms=verified_step(r,'model');q,qs=verified_step(r,'refs')
    out={'id':r['id'],'created':r['created'],'source':r['source'],'planner':r['planner'],'question':r['question'],
         'signal_state':ss,'model_state':ms,'refs_state':qs,'signal':None,'model':None,'ref_count':None}
    if ss=='verified':
        o=s['output'];p=s['input']
        # Signal group intentionally keeps analysis source domain, physical measurement,
        # native time representation, segment settings, and unit together.
        out['signal']={'channel':o['meta']['channel'],'channel_id':p['channel'],'unit':o['meta']['unit'],'count':o['count'],'start':o['start'],
          'fs':o['fs'],'timed':o['timed'],'window':p['window'],'band':o.get('band'),'interval':o.get('interval'),
          'mean':metric(o,'均值'),'rms':metric(o,'RMS'),'std':metric(o,'标准差'),'kurtosis':metric(o,'峭度（Pearson）'),
          'crest':metric(o,'峰值因子'),'peak_to_peak':metric(o,'峰峰值')}
    if ms=='verified':
        m=m['output'];c=m.get('comparison')
        v={'method':m['method'],'title':m['title'],'split':m['split'],'label':c['label'] if c else None,'accuracy':None,'recall':None,'fpr':None,'counts':None}
        art=m.get('model_artifact');v['artifact']={k:art[k] for k in ('id','name','config','model_sha256','replay')} if art else None
        v['window']=art['config']['window'] if art else (2048 if r['source']['kind']=='bearing' else None)
        if c and r['source']['kind']=='bearing':
            v['accuracy']=[{'name':str(a),'correct':int(b),'total':int(n),'rate':ratio(b,n)} for a,b,n in c['rows']]
        if c and r['source']['kind']=='diesel':
            (_,tn,fp),(_,fn,tp)=c['rows'];v['counts']={'tn':tn,'fp':fp,'fn':fn,'tp':tp};v['recall']=ratio(tp,tp+fn);v['fpr']=ratio(fp,fp+tn)
        out['model']=v
    if qs=='verified':out['ref_count']=len(q['output']['hits'])
    return out

def signal_key(v):
    s=v['signal']
    if s is None:return None
    return (v['source']['kind'],s['channel_id'],s['channel'],s['unit'],s['count'],s['start'],s['fs'],s['timed'],s['window'],tuple(s['band'] or []))

def comparison(records):
    rows=[summaries(r) for r in records];groups={}
    for v in rows:
        k=signal_key(v)
        if k is not None:groups.setdefault(k,[]).append(v)
    return rows,[g for g in groups.values() if len(g)>=2]
