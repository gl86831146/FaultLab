"""Public-data index, local file inspection and persistent dataset operations."""
import json,zipfile
import numpy as np
from fastapi import APIRouter,HTTPException,Header,Form,File,UploadFile
from signal_lab import router as sig
from . import store

router=APIRouter(prefix='/dataset-lab',tags=['数据集管理'])
def local(v):sig.local(v)
def bad(e):
    if isinstance(e,FileNotFoundError):return HTTPException(404,'数据记录不存在。')
    if isinstance(e,(ValueError,TypeError,KeyError,IndexError,OverflowError)):return HTTPException(400,str(e)[:300])
    return HTTPException(400,'无法读取数据，请检查文件格式、内容及归档完整性。')

def public_catalog():
    cat=sig.catalog();out=[]
    for src in cat['sources']:
        bearing=src['kind']=='bearing'
        out.append({**src,'title':src['label'],'collection':'CWRU' if bearing else 'Marine Engine Fault',
            'mode':'uniform' if bearing else 'timestamp','fs':12000 if bearing else None,'archived':False,'public':True})
    return out,cat['warning']

@router.get('/catalog')
def catalog(x_local:str=Header('')):
    local(x_local);pub,warning=public_catalog()
    saved=[{**store.brief(r),'label':r['title'],'collection':'本地导入','public':False} for r in store.records()]
    return {'records':pub+saved,'warning':warning,'limits':{'files':store.MAX_RECORDS,'bytes':store.MAX_BYTES,'file_bytes':store.MAX_FILE}}

@router.get('/signal-sources')
def signal_sources(x_local:str=Header('')):
    local(x_local)
    return {'sources':[{'id':r['id'],'kind':r['kind'],'label':r['title'],'channels':r['channels'],'mode':r['mode']}
                       for r in store.records() if not r['archived']]}

def preview(t,x,fs,meta):
    n=len(x)
    valid=np.isfinite(x)&(np.abs(x)<=1e9)
    # A contiguous prefix only; don't connect across missing observations.
    end=min(n,512);prefix=x[:end];good=valid[:end]
    time=t[:end] if t is not None else np.arange(end)/fs
    return {'rows':n,'invalid':int(n-valid.sum()),'min':float(x[valid].min()) if valid.any() else None,'max':float(x[valid].max()) if valid.any() else None,
        'mean':float(x[valid].mean()) if valid.any() else None,'fs':fs,'interval':[float(np.diff(t).min()),float(np.diff(t).max())] if t is not None and n>1 else None,
        'meta':meta,'x':time.tolist(),'y':[float(v) if ok else None for v,ok in zip(prefix,good)]}

@router.get('/detail/{source}')
def detail(source:str,channel:str='',x_local:str=Header('')):
    local(x_local)
    try:
        if source.startswith('dataset-'):
            r=store.load(source);ch=channel or r['channels'][0]['id'];t,x,fs,meta=store.channel_data(r,ch)
            return {'record':{**r,'public':False,'collection':'本地导入'},'preview':preview(t,x,fs,meta)}
        src=next((s for s in public_catalog()[0] if s['id']==source),None)
        if src is None:raise FileNotFoundError()
        ch=channel or src['channels'][0]['id']
        if ch not in {c['id'] for c in src['channels']}:raise ValueError('通道不存在。')
        i=int(source.split('-')[1])
        if src['kind']=='bearing':
            x,fs,meta=sig.cwru(i);t=None;file=sig.bearing_path(i)
            src.update(filename=file.name,bytes=file.stat().st_size,provenance='Case Western Reserve University Bearing Data Center · 公开轴承驱动端记录',origin='https://engineering.case.edu/bearingdatacenter',group=f'{sig.CODES[i][1]} HP',fault_label=sig.CODES[i][0])
        else:
            t,x,meta=sig.marine(i,ch);fs=None;name,label=sig.marine_files()[i]
            with zipfile.ZipFile(sig.ROOT/'diesel_lab/marine.zip') as z:size=z.getinfo(name).file_size
            src.update(filename=name.split('/')[-1],bytes=size,provenance='Marine Engine Fault · MU323DGSC · Zenodo 数据集',origin='https://doi.org/10.5281/zenodo.19857425',group=source,fault_label=label)
        return {'record':src,'preview':preview(t,x,fs,meta)}
    except (ValueError,TypeError,KeyError,IndexError,OSError,OverflowError,zipfile.BadZipFile) as e:raise bad(e) from e

def read_file(file):
    return file.file.read(store.MAX_FILE+1),file.filename or ''

@router.post('/inspect')
def inspect(file:UploadFile=File(...),x_local:str=Header('')):
    local(x_local)
    try:
        raw,name=read_file(file);_,info=store.examine(raw,name)
        return info
    except Exception as e:raise bad(e) from e

@router.post('/import')
def import_file(file:UploadFile=File(...),config:str=Form(...),x_local:str=Header('')):
    local(x_local)
    try:
        if len(config)>20000:raise ValueError('配置过长。')
        raw,name=read_file(file)
        return store.save(raw,name,json.loads(config))
    except Exception as e:raise bad(e) from e

@router.post('/archive/{source}')
def archive(source:str,archived:bool=Form(...),x_local:str=Header('')):
    local(x_local)
    try:
        with store.LOCK:
            r=store.load(source);r['archived']=archived;store.write_meta(r)
            return store.brief(r)
    except Exception as e:raise bad(e) from e
