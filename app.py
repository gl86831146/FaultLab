from pathlib import Path
from io import BytesIO
import json, webbrowser, threading
import numpy as np
import pandas as pd
from fastapi import FastAPI, UploadFile, HTTPException, Form
from fastapi.responses import FileResponse, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

root = Path(__file__).resolve().parent
app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost","127.0.0.1"])


@app.get("/")
def home():
    return FileResponse(root/"index.html")

def sample(kind):
    rng = np.random.default_rng(21)
    t = np.arange(4096)/1024
    if kind=="bearing":
        a = .35*np.sin(2*np.pi*48*t)+rng.normal(0,.1,len(t))
        a += ((t>2.5)&(t<3.25))*np.sin(2*np.pi*172*t)
        return pd.DataFrame({"振动加速度_g":a})
    return pd.DataFrame({"排气温度_C":410+rng.normal(0,2,len(t))+35*((t>2.2)&(t<3.1)),
                         "转速_rpm":1500+rng.normal(0,4,len(t)), "油压_kPa":320+rng.normal(0,3,len(t))})

@app.get("/sample/{kind}")
def download(kind:str):
    return Response(sample(kind).to_csv(index=False).encode("utf-8-sig"),media_type="text/csv")

def analyze(x,kind,fs):
    # Equal-duration windows. The first eight are assumed to be a steady baseline.
    n=len(x)//32
    windows=x[:32*n].reshape(32,n)
    metric=np.std(windows,axis=1) if kind=="bearing" else windows.mean(axis=1)
    ref=metric[:8]
    center=ref.mean()
    limit=max(3*ref.std(ddof=1),abs(center)*.01,1e-12)
    idx=np.flatnonzero(np.abs(metric-center)>limit)
    idx=idx[idx>=8]
    spectrum=np.abs(np.fft.rfft((x-x.mean())*np.hanning(len(x))))*4/len(x)
    spectrum[0]=0
    peak=int(spectrum.argmax())
    return dict(mean=float(x.mean()),rms=float(np.sqrt(np.mean(x*x))),peak=float(np.max(abs(x))),
        hz=peak*fs/len(x) if spectrum[peak]>1e-12 else None,
        start=float(center),limit=float(limit),count=len(idx),window=n,
        events=[[i*n/fs,(i+1)*n/fs] for i in idx.tolist()],
        wave=x[::max(1,len(x)//4096)].tolist(),spec=spectrum.tolist() if len(spectrum)<=4096 else
        [float(a.max()) for a in np.array_split(spectrum,4096)])

@app.post("/detect")
async def detect(kind:str=Form(),fs:float=Form(),file:UploadFile|None=None):
    if kind not in ("bearing","diesel") or not .001<=fs<=1e8:
        raise HTTPException(400,"请检查设备和采样率")
    if file:
        raw=await file.read(10000001)
        if len(raw)>10000000: raise HTTPException(400,"文件不能超过 10 MB")
        try:
            if file.filename.lower().endswith(".xlsx"):
                df=pd.read_excel(BytesIO(raw),nrows=200001)
            else:
                try: df=pd.read_csv(BytesIO(raw))
                except UnicodeDecodeError: df=pd.read_csv(BytesIO(raw),encoding="gb18030")
        except Exception:
            raise HTTPException(400,"无法读取，请使用带表头的 CSV 或 XLSX 文件")
    else:
        df=sample(kind)
        fs=1024
    if not 256<=len(df)<=200000 or len(df.columns)>32:
        raise HTTPException(400,"需要 256 至 200000 行等间隔采样数据，最多 32 列")
    result=[]
    for c in df.columns:
        if str(c).lower().strip().startswith(("time","时间","日期","index","序号","unnamed:")): continue
        x=pd.to_numeric(df[c],errors="coerce").to_numpy(dtype=float)
        if np.isfinite(x).all() and np.max(abs(x))<1e50:
            result.append(dict(name=str(c),**analyze(x,kind,fs)))
    if not result: raise HTTPException(400,"未找到完整数值列，请检查缺失值和表头")
    return dict(fs=fs,rows=len(df),channels=result,ignored=len(df.columns)-len(result))

from routes import router
app.include_router(router)
from experiment_v2 import router as research_router
app.include_router(research_router)
from agent_lab.router import router as agent_router
app.include_router(agent_router)
from signal_lab.router import router as signal_router
app.include_router(signal_router)
from workflow_lab.router import router as workflow_router
app.include_router(workflow_router)
from report_lab.router import router as report_router
app.include_router(report_router)
from dataset_lab.router import router as dataset_router
app.include_router(dataset_router)
from training_lab.router import router as training_router
app.include_router(training_router)
from rag_lab.router import router as rag_router
app.include_router(rag_router)
from answer_lab.router import router as answer_router
app.include_router(answer_router)
from case_lab.router import router as case_router
app.include_router(case_router)
from center_lab.router import router as center_router
app.include_router(center_router)
from maintenance_lab.router import router as maintenance_router
app.include_router(maintenance_router)

from adaptive_lab.router import router as adaptive_router
app.include_router(adaptive_router)
from adaptive_lab.dialog import router as dialog_router
app.include_router(dialog_router)
from answer_lab.streaming import router as stream_router
app.include_router(stream_router)
from semantic_lab.router import router as semantic_router
app.include_router(semantic_router)
from account_lab.router import Gate,router as account_router
app.include_router(account_router)
app.add_middleware(Gate)

# Optional Vue build shares the existing account gate and API origin.
vue_dist = root / "web" / "dist"
if (vue_dist / "index.html").is_file():
    from fastapi.staticfiles import StaticFiles
    app.mount("/next", StaticFiles(directory=vue_dist, html=True), name="vue_preview")


if __name__=="__main__":
    import uvicorn
    import socket
    def launch():
        import time
        for _ in range(40):
            try:
                with socket.create_connection(("127.0.0.1",8766),timeout=.25):
                    import sys
                    path = '/next/' if '--vue' in sys.argv else '/#chat'
                    webbrowser.open("http://127.0.0.1:8766" + path)
                    return
            except OSError: time.sleep(.25)
    threading.Thread(target=launch,daemon=True).start()
    uvicorn.run(app,host="127.0.0.1",port=8766)


