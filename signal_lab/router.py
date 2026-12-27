"""API for the existing local FaultLab server (no model/API key needed)."""
from pathlib import Path
import csv,io,json,zipfile
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.signal import resample_poly
from fastapi import APIRouter,HTTPException,UploadFile,File,Form,Header
from .core import regular,metrics,curve,markers,decompose

ROOT=Path(__file__).resolve().parent.parent
router=APIRouter(prefix='/signal',tags=['信号处理'])
LIMIT=16*1024*1024
CODES={i:(label,h) for start,label in [(97,'正常'),(105,'内圈'),(118,'滚动体'),(130,'外圈（6 点）')] for h,i in enumerate(range(start,start+4))}
def local(v):
    if v!='1':raise HTTPException(403,'仅允许本地平台调用')
def bearing_path(i):
    return ROOT/('four/normal' if i<105 else 'cwru_lab/data')/f'{i}.mat'
def marine_files():
    path=ROOT/'diesel_lab/marine.zip'
    if not path.is_file():return []
    with zipfile.ZipFile(path) as z:
        files=[n for n in z.namelist() if n.lower().endswith('.csv') and not n.startswith('__MACOSX/')]
        # Use the original 15 experiment records, not unrelated CSVs.
        m=ROOT/'diesel_lab/metrics.json'
        if not m.exists():return []
        rows=json.loads(m.read_text('utf-8-sig'))['rows']
        res=[]
        for r in rows:
            filename=str(r['file']).replace('\\','/').split('/')[-1]
            matches=[n for n in files if n.split('/')[-1]==filename]
            if len(matches)!=1:raise ValueError('柴油机试验记录与 ZIP 文件未能一一对应：'+filename)
            res.append((matches[0],str(r.get('name',r.get('label',filename)))))
        return res
def read_header(z,name):
    with z.open(name) as f:
        lines=[f.readline().decode('utf-8-sig',errors='replace') for _ in range(3)]
    delim=csv.Sniffer().sniff(''.join(lines),delimiters=',;\t').delimiter
    rows=list(csv.reader(lines,delimiter=delim))
    if len(rows)!=3 or len({len(r) for r in rows})!=1:raise ValueError('柴油机文件表头格式异常。')
    times=[i for i in range(len(rows[0])) if any(r[i].strip().lower()=='time_rel' for r in rows[:2])]
    if len(times)!=1:raise ValueError('找不到唯一 Time_rel 时间列。')
    ti=times[0]
    if rows[2][ti].strip().lower() not in ('s','sec','seconds','[s]','(s)','second',''):raise ValueError('Time_rel 单位不是已知秒单位。')
    channels=[dict(id=str(i),label=(rows[0][i]+' · '+rows[1][i]).strip(' ·'),unit=rows[2][i].strip()) for i in range(len(rows[0])) if i!=ti and rows[1][i].strip()]
    return delim,ti,channels
@router.get('/catalog')
def catalog():
    out=[dict(id=f'cwru-{i}',label=f'{i} · {label} · 负载 {h} hp',kind='bearing',channels=[dict(id='DE',label='驱动端振动',unit='g')]) for i,(label,h) in CODES.items() if bearing_path(i).exists()]
    warning=''
    try:
        files=marine_files()
        if files:
            with zipfile.ZipFile(ROOT/'diesel_lab/marine.zip') as z:
                for i,(n,label) in enumerate(files):
                    _,_,channels=read_header(z,n)
                    out.append(dict(id=f'marine-{i}',label=f'{i+1:02d} · {label}',kind='diesel',channels=channels))
    except (ValueError,KeyError,OSError,zipfile.BadZipFile,csv.Error) as e:warning='柴油机数据目录暂不可用：'+str(e)
    return dict(sources=out,warning=warning)
def cwru(i):
    label,h=CODES[i];p=bearing_path(i);key=f'X{i:03}_DE_time'
    x=loadmat(p,variable_names=[key])[key].ravel().astype(float)
    if i<105:x=resample_poly(x,1,4)
    return x,12000.,dict(source=f'CWRU {i} · {label} · {h} hp',channel='驱动端振动',unit='g',note='正常记录从 48 kHz 抗混叠降采样到 12 kHz，与原实验一致。' if i<105 else '故障记录原始 12 kHz。')
def marine(i,ch):
    files=marine_files()
    if not 0<=i<len(files):raise ValueError('试验编号不存在。')
    n,label=files[i]
    with zipfile.ZipFile(ROOT/'diesel_lab/marine.zip') as z:
        delim,ti,cols=read_header(z,n)
        col=next((c for c in cols if c['id']==ch),None)
        if col is None:raise ValueError('请选择柴油机通道。')
        ci=int(ch)
        if z.getinfo(n).file_size>100*1024*1024:raise ValueError('数据记录超出本地分析限制。')
        with z.open(n) as f:
            df=pd.read_csv(f,skiprows=3,header=None,sep=delim,usecols=[ti,ci],nrows=200001,encoding='utf-8-sig')
    if len(df)>200000:raise ValueError('记录超出 200000 行。')
    t=pd.to_numeric(df[ti],errors='coerce').to_numpy(float);x=pd.to_numeric(df[ci],errors='coerce').to_numpy(float)
    if not np.isfinite(t).all() or np.any(np.diff(t)<=0):raise ValueError('Time_rel 必须为有限且严格递增的秒时间戳；不自动填补或排序。')
    return t,x,dict(source=f'柴油机公开试验 · {label}',channel=col['label'],unit=col['unit'] or '原始单位',note='按原始 Time_rel 秒时间戳绘制；不假定等间隔采样，不执行 FFT/包络谱/STFT/VMD。')
def uploaded(raw,name,ch,fs):
    if not name:raise ValueError('请选择上传文件。')
    if name.lower().endswith('.csv'):
        try:df=pd.read_csv(io.BytesIO(raw),nrows=200001,encoding='utf-8-sig')
        except UnicodeDecodeError:df=pd.read_csv(io.BytesIO(raw),nrows=200001,encoding='gb18030')
    elif name.lower().endswith('.xlsx'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>80*1024*1024:raise ValueError('Excel 解压后过大。')
        df=pd.read_excel(io.BytesIO(raw),nrows=200001,engine='openpyxl')
    else:raise ValueError('仅接受带表头的 CSV 或 XLSX。')
    if len(df)>200000 or not 1<=len(df.columns)<=100:raise ValueError('文件限制：200000 行、100 列。')
    ci=int(ch)
    if not 0<=ci<len(df.columns):raise ValueError('上传列号从 1 开始，超出表格范围。')
    if not 0<fs<=1e8:raise ValueError('必须填写真实的等间隔采样率。')
    x=pd.to_numeric(df.iloc[:,ci],errors='coerce').to_numpy(float)
    return x,fs,dict(source=Path(name).name,channel=str(df.columns[ci]),unit='原始单位',note='上传者确认此列为等间隔采样信号；未自动估计采样率。')
@router.post('/analyze')
def analyze(source:str=Form(...),channel:str=Form('DE'),fs:float=Form(0),start:int=Form(0),count:int=Form(4096),window:int=Form(512),lo:float=Form(0),hi:float=Form(0),vmd:bool=Form(False),k:int=Form(3),alpha:float=Form(2000),file:UploadFile|None=File(None),x_local:str|None=Header(None)):
    local(x_local)
    try:
        if not 0<=start<=2_000_000 or not 64<=count<=65536:raise ValueError('起点或片段长度无效。')
        timed=source.startswith('marine-')
        if source.startswith('cwru-'):
            x,fs,meta=cwru(int(source[5:]));t=None
        elif source.startswith('dataset-'):
            from dataset_lab.store import signal_data
            t,x,fs,meta=signal_data(source,channel);timed=t is not None
        elif timed:t,x,meta=marine(int(source[7:]),channel)
        elif source=='upload' and file:
            raw=file.file.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('上传文件不得超过 16 MB。')
            x,fs,meta=uploaded(raw,file.filename,channel,fs);t=None
        else:raise ValueError('请选择有效数据。')
        total=len(x);x=x[start:start+count]
        if len(x)<64 or not np.isfinite(x).all() or np.abs(x).max()>1e9:raise ValueError('片段不足 64 点或包含缺失、非数字或超范围值。')
        result=dict(meta=meta,total=total,start=start,count=len(x),fs=None if timed else fs,timed=timed)
        if timed:
            if vmd or lo or hi:raise ValueError('非等间隔数据不进行频域处理。')
            tt=t[start:start+count];result.update(stats=metrics(x),wave=curve(tt,x),interval=[float(np.diff(tt).min()),float(np.diff(tt).max())])
        else:
            result.update(regular(x,fs,start/fs,window,lo,hi))
            if vmd:
                n=min(len(x),8192);result['vmd']=decompose(x[:n],fs,k,alpha);result['vmd']['count']=n
        return result
    except (ValueError,KeyError,IndexError,OSError,OverflowError,zipfile.BadZipFile,csv.Error) as e:raise HTTPException(400,str(e)) from e
@router.post('/frequencies')
def frequencies(rpm:float=Form(...),n:int=Form(...),d:float=Form(...),D:float=Form(...,alias='diameter'),angle:float=Form(0),x_local:str|None=Header(None)):
    local(x_local)
    try:return dict(markers=markers(rpm,n,d,D,angle))
    except ValueError as e:raise HTTPException(400,str(e)) from e
