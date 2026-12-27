from fastapi import APIRouter,HTTPException,UploadFile,Form,Header
from fastapi.responses import Response
from pathlib import Path
from io import BytesIO
import pandas as pd
import numpy as np
from threading import Lock
from hashlib import sha256
from routes import search
from .models import records,marine,bearing,diesel,LABELS,HEAD,HASHES
router=APIRouter()
lock=Lock()

@router.get('/agent/sample/{kind}')
def sample(kind:str):
    if kind=='bearing':df=pd.DataFrame({'acceleration_g':records()[105][0]})
    elif kind=='diesel':df=pd.DataFrame(marine()[4][2],columns=HEAD)
    else:raise HTTPException(404,'没有此样例')
    return Response(df.to_csv(index=False).encode('utf-8-sig'),media_type='text/csv',
        headers={'Content-Disposition':f'attachment; filename="{kind}-sample.csv"'})

def uploaded(file,kind,channel,fs):
    raw=file.file.read(16000001)
    if not 0<len(raw)<=16000000:raise ValueError('请上传非空文件，最大 16 MB。')
    ext=Path(file.filename or '').suffix.lower()
    if ext=='.mat':
        code=next((int(k) for k,v in HASHES.items() if v==sha256(raw).hexdigest()),None)
        if code is None or kind=='diesel':raise ValueError('MAT 只支持内置的 16 份原版 CWRU 文件，其他数据请转为 CSV。')
        return 'bearing',records()[code][0],f'CWRU {code} · 驱动端，统一为 12 kHz'
    try:
        if ext=='.xlsx':
            df=pd.read_excel(BytesIO(raw),nrows=200001)
        elif ext=='.csv':
            try:text=raw.decode('utf-8-sig')
            except UnicodeDecodeError:text=raw.decode('gb18030')
            skip=[1,2] if text.startswith('Time_abs,Time_rel,Anomaly State,') and not text.splitlines()[1].split(',')[0].replace('.','',1).isdigit() else None
            df=pd.read_csv(BytesIO(text.encode()),skiprows=skip,nrows=200001)
        else:raise TypeError
    except Exception as e:raise ValueError('文件读取失败。请使用带表头的 CSV 或 XLSX。') from e
    df.columns=[str(c).strip() for c in df.columns]
    if not 1<=len(df)<=200000 or len(df.columns)>100 or df.columns.duplicated().any():raise ValueError('请使用 1 至 200000 行、不超过 100 列且列名唯一的数据表。')
    marine_like='Engine Speed' in df or len(set(HEAD)&set(df.columns))>=3
    if kind=='auto':
        if marine_like:kind='diesel'
        elif channel or any(is_acc(c) for c in df.columns):kind='bearing'
        else:raise ValueError('未能识别设备。请手动选择设备，并为轴承指定单位为 g 的加速度列。')
    if kind=='diesel':
        missing=[c for c in HEAD if c not in df]
        if missing:raise ValueError(f'缺少 {len(missing)} 个柴油机通道，如 '+', '.join(missing[:3])+'。请按样例列名导入，或到故障检测做通用趋势分析。')
        x=df[HEAD].apply(pd.to_numeric,errors='coerce').to_numpy(float)
        if len(x)<32:raise ValueError('柴油机至少需要 32 个采样点。')
        return kind,x,'MU323DGSC · 25 项测量通道'
    candidates=[c for c in df.columns if is_acc(c)]
    if not channel and len(candidates)==1:channel=candidates[0]
    if channel not in df:raise ValueError('请填写唯一的加速度列名，例如 '+ '、'.join((candidates or list(df.columns))[:4]))
    if fs!=12000:raise ValueError('当前轴承模型仅适配 12000 Hz、单位 g 的驱动端振动，请核实实际采样率。')
    return kind,pd.to_numeric(df[channel],errors='coerce').to_numpy(float),'振动通道 · '+channel[:70]

def is_acc(c):
    return c.lower() in ('acceleration_g','vibration_g','振动加速度_g','加速度_g','de_g','振动_g')

from .public_data import pick,compare_bearing,compare_diesel

def analyze(kind,x,source,public_id=''):
    comparison=None
    if not np.isfinite(x).all() or np.max(np.abs(x))>1e9:raise ValueError('输入存在缺失、异常量级或非数值项，请检查所选通道。')
    if kind=='bearing':
        if len(x)<2048:raise ValueError('轴承信号至少需要 2048 个连续采样点。')
        hold,rf,cnn=bearing(x)
        if public_id:comparison=compare_bearing(public_id,hold,rf,cnn)
        a,b=[np.bincount(y,minlength=4) for y in (rf,cnn)]
        i=int(a.argmax())
        agree=i==int(b.argmax()) and min(a[i],b[i])>len(rf)/2
        title='两种模型均倾向于'+LABELS[i] if agree else '未形成一致多数，需复核'
        stats=[['采样点',str(len(x))],['完整窗口',str(len(rf))],['去均值 RMS',f'{x.std():.4g} g']]
        heads=['类别','随机森林窗口','轻量 CNN 窗口']
        rows=[[n,int(a[j]),int(b[j])] for j,n in enumerate(LABELS)]
        detail=f'每窗 2048 点，尾部 {len(x)%2048} 点未分类。两模型有 {int((rf==cnn).sum())}/{len(rf)} 个窗口判断相同。'
        note='CWRU 驱动端四分类，仅覆盖正常及三类单点故障。样本量小，外部设备可能超出训练范围。请结合转速、包络谱和轴承几何参数复核。'
        query='轴承 '+(LABELS[i] if agree else '')+' 振动 包络谱 故障诊断'
        method='随机森林 + 轻量 1D-CNN（RMS 归一化）'
        split=f'已排除 {hold} HP 全部训练记录' if hold is not None else '使用 16 份参考记录训练，未核实与输入的独立性'
        device='轴承'
    else:
        if not np.any(x.std(0)>1e-10):raise ValueError('所有通道均为恒定值，无法可靠分析。')
        hold,y=diesel(x)
        if public_id:comparison=compare_diesel(public_id,hold,y)
        n=int(y.sum())
        title=f'模型标出 {n} 个异常点' if n else '本段未检出异常点'
        stats=[['采样点',str(len(y))],['异常点占比',f'{y.mean():.1%}'],['测量通道','25']]
        edges=np.diff(np.r_[0,y,0])
        spans=sorted(zip(np.where(edges==1)[0],np.where(edges==-1)[0]),key=lambda p:p[0]-p[1])
        rows=[[int(i+1),int(j),int(j-i)] for i,j in spans[:5]]
        heads=['起始行（从 1 计）','结束行','连续异常点']
        detail=f'共 {len(spans)} 段连续异常，最多展示最长的 5 段。行号从第一条数据开始。'
        note='仅识别正常与异常，无法确定失火或故障部件。15 份留出试验异常召回率 71.67%，正常误报率 45.39%。请核对单位、负载和传感器漂移。'
        query='柴油机 多元统计 微弱故障 检测'
        method='MU323DGSC · 随机森林'
        split='已将匹配的整次试验排除在训练集外' if hold is not None else '使用 15 份参考记录训练，未核实与输入的独立性'
        device='柴油机'
    summary='。'.join([device+' · '+title,method,'，'.join(k+' '+v for k,v in stats),detail.rstrip("。"),split,note])
    try:hits=search(query,device)[:4]
    except Exception:hits=[]
    return dict(comparison=comparison,device=device,source=source,method=method,title=title,stats=stats,heads=heads,rows=rows,detail=detail,note=note,split=split,summary=summary,hits=hits)

@router.post('/agent/run')
def run(file:UploadFile|None=None,kind:str=Form('auto'),demo:str=Form(''),channel:str=Form(''),fs:float=Form(0),x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从本地页面操作。')
    if kind not in ('auto','bearing','diesel'):raise HTTPException(400,'未知设备')
    if not lock.acquire(blocking=False):raise HTTPException(409,'已有诊断正在进行，请稍后重试。')
    try:
        if not file and demo.startswith(('cwru-','marine-')):
            return analyze(*pick(demo),public_id=demo)
        if file and not demo:args=uploaded(file,kind,channel.strip(),fs)
        elif not file and demo=='bearing':args=('bearing',records()[105][0],'实测样例 · CWRU 105 · 驱动端')
        elif not file and demo=='diesel':args=('diesel',marine()[4][2],'实测样例 · MU323DGSC · 40% 负载')
        else:raise ValueError('请上传文件或选择一份实测样例。')
        return analyze(*args)
    except ValueError as e:raise HTTPException(400,str(e)[:200])
    finally:lock.release()


