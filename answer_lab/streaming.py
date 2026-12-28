"""DeepSeek SSE to local newline-delimited JSON. Only audited final events are saved."""
import json
import time
from threading import Event
from urllib import request
from fastapi import APIRouter, Form, Header, HTTPException
from fastapi.responses import StreamingResponse
from starlette.concurrency import iterate_in_threadpool
import routes
from . import generation as gen

router=APIRouter()

def packet(kind, **fields):
    return (json.dumps(dict(type=kind,**fields),ensure_ascii=False,allow_nan=False)+'\n').encode()

def events(q,hits,summary,key,stop):
    if not hits:
        yield packet('final',result=gen.public(gen.no_evidence([])))
        return
    yield packet('sources',hits=hits)
    if stop.is_set():return
    start=time.perf_counter()
    body=dict(gen.payload(q,hits,summary),stream=True)
    req=request.Request('https://api.deepseek.com/chat/completions',
        data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+key,
        'Content-Type':'application/json','Accept':'text/event-stream'})
    parts=[];finish=None;meta={};size=0
    try:
        with request.urlopen(req,timeout=65) as response:
            for raw in response:
                if stop.is_set():return
                if not raw.startswith(b'data:'):continue
                data=raw[5:].strip()
                if not data:continue
                if data==b'[DONE]':
                    if not finish:break
                    result=gen.finalize(''.join(parts),hits,finish if finish=='stop' else 'length',meta,start)
                    yield packet('final',result=gen.public(result))
                    return
                chunk=json.loads(data)
                if 'error' in chunk:raise ValueError('stream error')
                for k in ('model','usage'):
                    if chunk.get(k) is not None:meta[k]=chunk[k]
                for choice in chunk.get('choices') or []:
                    if choice.get('index',0)!=0:continue
                    delta=(choice.get('delta') or {}).get('content')
                    if delta:
                        if not isinstance(delta,str) or finish:raise ValueError('bad delta')
                        size+=len(delta)
                        if size>64000:raise ValueError('size')
                        parts.append(delta)
                        yield packet('delta',text=delta)
                    finish=choice.get('finish_reason') or finish
        yield packet('error',message='响应中途断开，未保存草稿。请核对连接后再试。')
    except Exception as exc:
        yield packet('error',message=routes.remote_error(exc)+'。未保存草稿。')

@router.post('/ask/stream')
def stream(q:str=Form(...),kind:str=Form('全部'),summary:str=Form(''),
           strategy:str='active',x_local:str=Header('')):
    if x_local!='1':raise HTTPException(403,'请从本地页面提问')
    if not q.strip():raise HTTPException(400,'请输入问题')
    hits=routes.search(q,kind,strategy)
    key=routes.key() if hits else None
    if hits and (routes.offline or not key):raise HTTPException(503,'请检查本机服务和 DeepSeek 密钥')
    async def generate():
        stop=Event()
        try:
            async for item in iterate_in_threadpool(events(q,hits,summary,key,stop)):
                yield item
        finally:
            stop.set()
    return StreamingResponse(generate(),media_type='application/x-ndjson',
        headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})