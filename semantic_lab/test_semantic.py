"""No downloads/API calls. Test index and retrieval orchestration with explicit fake model outputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from . import core
from . import models as m
from . import evaluate
from rag_lab import rerank
import routes
class FlatStub:
    """Synthetic exact inner-product interface, not the real FAISS library."""
    def __init__(self,n):self.n=n
    def add(self,v):self.v=v
    def search(self,q,k):
        s=q@self.v.T;order=np.argsort(-s,axis=1)[:,:k]
        return np.take_along_axis(s,order,axis=1),order
faiss_stub=SimpleNamespace(IndexFlatIP=FlatStub,omp_set_num_threads=lambda n:None)
def corpus():
    return SimpleNamespace(files=[
        dict(name='bearing.pdf',title='bearing',kind='轴承',pages=2),
        dict(name='diesel.pdf',title='diesel',kind='柴油机',pages=1)],
        rows=[(0,1,'bearing fault envelope'),(0,1,'bearing race vibration'),(0,2,'bearing harmonic'),(1,1,'diesel injection')])
def encode(texts,prefix,progress=None):
    v=np.zeros((len(texts),core.DIM),dtype=np.float32)
    for i,text in enumerate(texts):
        v[i,1 if 'diesel' in text or 'unknown' in text else 0]=1.
    if progress:progress(len(texts),len(texts))
    return v
def cross(q,texts):
    return np.array([2. if ('bearing' in q and 'bearing' in t) or ('diesel' in q and 'diesel' in t) else -4. for t in texts],dtype=np.float32)
def lexical(q,kind,idx):
    if 'bearing' not in q or kind=='柴油机':return []
    return [dict(**idx.files[0],page=1,text=idx.rows[0][2])]
def test():
    idx=corpus()
    with TemporaryDirectory() as d,patch.object(core,'INDEX',Path(d)/'index.npz'),patch.object(core,'_CACHE',None),\
      patch.object(core,'runtime_available',return_value=True),patch.object(m,'present',return_value=True),\
      patch.object(core,'encode',side_effect=encode),patch.object(core,'cross_scores',side_effect=cross),\
      patch.object(rerank,'search',side_effect=lexical),patch.dict('sys.modules',{'faiss':faiss_stub}):
        assert not core.status(idx)['ready']
        report=core.build(idx)
        assert report['chunks']==4 and report['dimension']==384
        assert core.status(idx)['ready']
        hits=core.search('bearing fault','轴承',idx)
        assert len(hits)==2 and all(h['kind']=='轴承' for h in hits)
        assert len({(h['name'],h['page']) for h in hits})==len(hits)
        assert hits[0]['retriever']==core.VERSION and 'reranker_logit' in hits[0]
        assert not core.search('unknown','轴承',idx)
        assert core.search('diesel fault','柴油机',idx)[0]['kind']=='柴油机'
        assert not core.search('bearing fault','柴油机',idx)
        idx.rows.append((0,2,'new chunk'))
        assert not core.status(idx)['ready']
        try:core.search('bearing fault','轴承',idx)
        except ValueError as e:assert '过期' in str(e)
        else:raise AssertionError('stale index accepted')
    # Check actual E5 pooling and normalized vectors given mock ONNX token output.
    x=np.zeros((2,3,core.DIM),np.float32);x[0,:2,0]=2;x[1,:,1]=1;x[0,2,2]=100
    mask=np.array([[1,1,0],[1,1,1]],dtype=np.int64)
    with patch.object(core,'_forward',return_value=(x,mask)):
        # After leaving the earlier encoder patch, the actual encode function is active.
        y=core.encode(['a','b'],'query: ')
        assert np.allclose(y[:,0:2],[[1,0],[0,1]]) and np.allclose(np.linalg.norm(y,axis=1),1)
    with patch.object(core,'runtime_available',return_value=False):
        assert not core.status()['ready']
    print('PASS: synthetic model/FAISS orchestration, persistence, normalized pooling, domain filter, deduplication, negative query, stale index and unavailable guards')
if __name__=='__main__':test()
