"""Local, immutable research data registry. Raw files stay inside private/."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from uuid import UUID,uuid4
from threading import RLock
import io,json,math,os,zipfile
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'private/dataset_records'
MAX_FILE=16*1024*1024
MAX_ROWS=200000
MAX_COLS=100
MAX_RECORDS=200
MAX_BYTES=1024*1024*1024
LOCK=RLock()

def check_id(s):
    if not isinstance(s,str) or not s.startswith('dataset-'):raise ValueError('无效的数据记录编号。')
    uid=s[8:]
    if str(UUID(uid))!=uid:raise ValueError('无效的数据记录编号。')
    return uid

def path_for(s):
    return DIR/(check_id(s)+'.json')

def load(s):
    p=path_for(s)
    if not p.is_file():raise FileNotFoundError('数据记录不存在。')
    return json.loads(p.read_text('utf8'))

def records():
    if not DIR.is_dir():return []
    out=[]
    for p in DIR.glob('*.json'):
        try:
            r=json.loads(p.read_text('utf8'))
            if path_for(r['id'])==p:out.append(r)
        except (OSError,ValueError,TypeError,KeyError):continue
    return sorted(out,key=lambda r:r['created'],reverse=True)

def write_meta(r):
    p=path_for(r['id']);tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),'utf8');os.replace(tmp,p)

def raw_path(r):
    ext=r['format']
    if ext not in ('csv','xlsx'):raise ValueError('归档格式异常。')
    return DIR/(check_id(r['id'])+'.'+ext)

def raw_verified(r):
    p=raw_path(r)
    if not p.is_file() or p.stat().st_size!=r['bytes']:raise ValueError('原始文件缺失或大小已改变。')
    raw=p.read_bytes()
    if sha256(raw).hexdigest()!=r['sha256']:raise ValueError('原始文件 SHA-256 不一致，停止使用。')
    return raw

def read_table(raw,name):
    if not 0<len(raw)<=MAX_FILE:raise ValueError('文件必须为 1 字节至 16 MB。')
    ext=Path(name or '').suffix.lower()
    if ext=='.csv':
        try:df=pd.read_csv(io.BytesIO(raw),encoding='utf-8-sig',nrows=MAX_ROWS+1)
        except UnicodeDecodeError:df=pd.read_csv(io.BytesIO(raw),encoding='gb18030',nrows=MAX_ROWS+1)
    elif ext=='.xlsx':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if len(z.infolist())>10000 or sum(i.file_size for i in z.infolist())>80*1024*1024:
                raise ValueError('Excel 解压后过大。')
        df=pd.read_excel(io.BytesIO(raw),nrows=MAX_ROWS+1,engine='openpyxl',sheet_name=0)
    else:raise ValueError('仅支持带单行表头的 CSV 或 XLSX（首个工作表）。')
    if not 64<=len(df)<=MAX_ROWS or not 1<=len(df.columns)<=MAX_COLS:raise ValueError('文件须有 64–200000 行、1–100 列。')
    if not isinstance(df.index,pd.RangeIndex):raise ValueError('表头与数据列数不一致。')
    return df,ext[1:]

def numbers(s):
    return pd.to_numeric(s,errors='coerce').to_numpy(dtype=float)

def quality(s,i):
    x=numbers(s);missing=int(s.isna().sum())
    finite=np.isfinite(x);non_numeric=int(len(x)-finite.sum())-missing
    huge=int((finite&(np.abs(x)>1e9)).sum())
    valid=x[finite]
    increasing=bool(finite.all() and len(x)>1 and np.all(np.diff(x)>0))
    return {'id':str(i),'name':str(s.name)[:160],'missing':missing,'invalid':max(non_numeric,0),'out_of_range':huge,
        'min':float(valid.min()) if len(valid) else None,'max':float(valid.max()) if len(valid) else None,
        'signal_ready':bool(finite.all() and not huge),'time_ready':increasing}

def examine(raw,name):
    df,ext=read_table(raw,name)
    cols=[quality(df.iloc[:,i],i) for i in range(len(df.columns))]
    rows=[[None if pd.isna(v) else str(v)[:100] for v in row] for row in df.head(6).itertuples(index=False,name=None)]
    return df,{'filename':Path(name).name,'format':ext,'bytes':len(raw),'sha256':sha256(raw).hexdigest(),
        'rows':len(df),'columns':cols,'preview':rows}

def short_text(s,length,required=False):
    if not isinstance(s,str):raise ValueError('元数据必须为文本。')
    s=s.strip()
    if len(s)>length or (required and not s):raise ValueError('请检查必填项与元数据长度。')
    return s

def save(raw,name,config):
    df,info=examine(raw,name)
    if not isinstance(config,dict):raise ValueError('导入配置无效。')
    title=short_text(config.get('title',''),100,True)
    kind=config.get('kind')
    if kind not in ('bearing','diesel'):raise ValueError('请选择设备类型。')
    mode=config.get('mode')
    if mode not in ('uniform','timestamp'):raise ValueError('请选择采样方式。')
    colmap={c['id']:c for c in info['columns']}
    channels=config.get('channels')
    if not isinstance(channels,list) or not 1<=len(channels)<=32:raise ValueError('请选择 1–32 个数值信号通道。')
    chosen=[]
    for c in channels:
        if not isinstance(c,dict):raise ValueError('通道配置无效。')
        ci=c.get('id')
        if not isinstance(ci,str) or ci not in colmap or not colmap[ci]['signal_ready'] or any(v['id']==ci for v in chosen):
            raise ValueError('信号通道必须为完整有限数值，不能重复、缺失或超范围。')
        unit=short_text(c.get('unit',''),40,True)
        chosen.append({'id':ci,'label':colmap[ci]['name'],'unit':unit})
    timecol=None;fs=None;interval=None
    if mode=='uniform':
        if config.get('confirmed') is not True:raise ValueError('必须确认真实等间隔采样。')
        try:fs=float(config.get('fs'))
        except (TypeError,ValueError):raise ValueError('填写实际采样率 Hz。')
        if not math.isfinite(fs) or not .001<=fs<=1e8:raise ValueError('采样率必须在 0.001–1e8 Hz。')
    else:
        timecol=config.get('time_column')
        if not isinstance(timecol,str) or timecol not in colmap or not colmap[timecol]['time_ready'] or any(c['id']==timecol for c in chosen):
            raise ValueError('时间列必须是严格递增、有限的秒时间戳，且不能同时作为信号通道。')
        t=numbers(df.iloc[:,int(timecol)]);dt=np.diff(t)
        if not np.isfinite(dt).all() or not np.isfinite(t[-1]-t[0]):raise ValueError('时间范围无效。')
        interval=[float(dt.min()),float(dt.max())]
    details={'title':title,'kind':kind,'mode':mode,'fs':fs,'time_column':timecol,'interval':interval,'channels':chosen,
             'fault_label':short_text(config.get('fault_label',''),80),'group':short_text(config.get('group',''),100),
             'provenance':short_text(config.get('provenance',''),250)}
    with LOCK:
        existing=records()
        if len(existing)>=MAX_RECORDS or sum(x['bytes'] for x in existing)+len(raw)>MAX_BYTES:raise ValueError('本地数据中心容量已达 200 条或 1 GiB（含归档）。')
        for r in existing:
            if r['sha256']==info['sha256'] and all(r[k]==v for k,v in details.items()):
                raise ValueError('相同原始文件和配置已导入（包括归档记录）。')
        r={k:info[k] for k in ('filename','format','bytes','sha256','rows','columns')}
        r.update(details,id='dataset-'+str(uuid4()),created=datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),archived=False)
        DIR.mkdir(exist_ok=True,parents=True);p=raw_path(r);tmp=p.with_suffix('.rawtmp')
        try:
            tmp.write_bytes(raw);os.replace(tmp,p);write_meta(r)
        except BaseException:
            tmp.unlink(missing_ok=True);p.unlink(missing_ok=True);raise
        return r

def channel_data(r,ch):
    col=next((c for c in r['channels'] if c['id']==ch),None)
    if col is None:raise ValueError('请选择已配置的信号通道。')
    raw=raw_verified(r);df,_=read_table(raw,r['filename'])
    if len(df)!=r['rows'] or str(df.columns[int(ch)])[:160]!=col['label']:raise ValueError('归档数据解析与原记录不一致。')
    x=numbers(df.iloc[:,int(ch)])
    if not np.isfinite(x).all() or np.abs(x).max()>1e9:raise ValueError('归档通道数值校验未通过。')
    timed=r['mode']=='timestamp'
    t=numbers(df.iloc[:,int(r['time_column'])]) if timed else None
    if timed and (not np.isfinite(t).all() or not np.isfinite(np.diff(t)).all() or np.any(np.diff(t)<=0)):
        raise ValueError('秒时间戳校验未通过。')
    meta={'source':r['title'],'channel':col['label'],'unit':col['unit'],'kind':r['kind'],
          'note':'本地归档实测/用户提供记录；' + ('按已确认的秒时间戳绘制，不执行频域分析。' if timed else '使用上传者确认的等间隔采样率。'),
          'dataset_id':r['id'],'sha256':r['sha256']}
    return t,x,r['fs'],meta

def signal_data(s,ch):
    r=load(s)
    if r['archived']:raise ValueError('该记录已归档，请先恢复。')
    return channel_data(r,ch)

def brief(r):
    return {k:r[k] for k in ('id','title','kind','mode','fs','rows','bytes','created','channels','fault_label','group','provenance','archived','filename')}
