"""Offline test of a clean code-only checkout; no paid calls or existing archive mutation."""
import os,sys,tempfile
from pathlib import Path
os.environ['FAULTLAB_OFFLINE']='1'
os.environ.pop('DEEPSEEK_API_KEY',None)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app import app
import knowledge as kb
from rag_lab import retriever
client=TestClient(app,base_url='http://127.0.0.1:8766')
assert client.get('/').status_code==200
assert client.get('/library').status_code==200
assert client.get('/signal/catalog').status_code==200
assert client.post('/detect',data={'kind':'bearing','fs':1024}).json()['rows']==4096
oldroot,oldindex=kb.ROOT,kb.index
try:
    with tempfile.TemporaryDirectory() as d:
        kb.ROOT=Path(d)
        kb.index=kb.Index()
        assert client.get('/library').json()['chunks']==0
        assert client.get('/search',params={'q':'bearing'}).json()==[]
        kb.ingest('smoke.txt',['Bearing fault detection uses vibration envelope spectrum and bearing signals.'],'通用')
        assert retriever.search('bearing','全部','legacy')
        assert client.get('/library').json()['chunks']>0
        assert client.get('/rag-eval/compare',params={'q':'bearing'},headers={'X-Local':'1'}).status_code==200
finally:
    kb.ROOT,kb.index=oldroot,oldindex
print('PASS: clean startup, UI, local detection, empty knowledge base, document import, retrieval')
