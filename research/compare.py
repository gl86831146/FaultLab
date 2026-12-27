"""Reproduce the CWRU pipeline benchmark from FaultLab, without accessing credentials."""
import sys, json, hashlib, platform
from pathlib import Path
from time import perf_counter
import numpy as np, scipy, sklearn, torch
from torch import nn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score
from scipy.io import loadmat
from scipy.signal import resample_poly
here=Path(__file__).resolve().parent
root=here.parent
sys.path.insert(0,str(root))
from experiment_v2 import features,read
torch.set_num_threads(2)
torch.use_deterministic_algorithms(True)

def dataset():
    hashes=json.loads((root/'four'/'hashes.json').read_text())
    rows=[]
    for label,start in enumerate([97,105,118,130]):
        for load in range(4):
            n=start+load
            path=(root/'cwru_lab/data' if label else root/'four/normal')/f'{n}.mat'
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=hashes[str(n)]:raise ValueError(path.name)
            if label:
                code,x=read(raw)
                assert code==n
            else:
                x=resample_poly(loadmat(path)[f'X{n:03}_DE_time'].ravel(),1,4)
            a=x[:len(x)//2048*2048].reshape(-1,2048)
            rows.append((load,n,label,a))
    return rows

def seq(x):
    # 16 ordered, non-overlapping frames. No information from a later window.
    frames=x.reshape(len(x),16,128)
    frames=frames-frames.mean(-1,keepdims=True)
    mag=abs(np.fft.rfft(frames*np.hanning(128),axis=-1)[:,:,1:])
    return np.log(1e-7+mag.reshape(len(x),16,16,4).mean(-1)).astype(np.float32)

class Net(nn.Module):
    def __init__(self,cnn):
        super().__init__()
        self.cnn=cnn
        self.body=(nn.Sequential(nn.Conv1d(16,24,3,padding=1),nn.ReLU(),nn.Conv1d(24,24,3,padding=1),nn.ReLU()) if cnn else nn.LSTM(16,24,batch_first=True))
        self.output=nn.Linear(24,4)
    def forward(self,x):
        y=self.body(x.transpose(1,2)).mean(2) if self.cnn else self.body(x)[0].mean(1)
        return self.output(y)

def predict(name,X,y,T,seed):
    if name=='RF':
        return RandomForestClassifier(random_state=seed,n_estimators=120,class_weight='balanced',n_jobs=1).fit(features(X.ravel()),y).predict(features(T.ravel()))
    if name.endswith('-RMS'):
        def norm(x):
            x=x-x.mean(axis=1,keepdims=True)
            return x/np.sqrt((x*x).mean(axis=1,keepdims=True)).clip(min=1e-9)
        X,T=norm(X),norm(T)
    torch.manual_seed(seed)
    a,b=seq(X),seq(T)
    mu=a.mean((0,1)); sd=a.std((0,1)).clip(min=1e-5)
    x,t=torch.tensor((a-mu)/sd),torch.tensor((b-mu)/sd)
    m=Net(name.startswith('1D-CNN'))
    optim=torch.optim.Adam(m.parameters(),lr=0.003)
    loss=nn.CrossEntropyLoss(weight=torch.tensor(len(y)/(4*np.bincount(y)),dtype=torch.float32))
    target=torch.tensor(y,dtype=torch.long)
    for _ in range(12):
        for idx in torch.randperm(len(x)).split(64):
            optim.zero_grad()
            loss(m(x[idx]),target[idx]).backward()
            optim.step()
    m.eval()
    with torch.no_grad():return m(t).argmax(1).numpy()

def run(models=('RF','1D-CNN','LSTM','1D-CNN-RMS','LSTM-RMS')):
    data=dataset()
    results=[]
    for hold in range(4):
        def group(test):
            part=[r for r in data if (r[0]==hold)==test]
            return [r[1] for r in part],np.vstack([r[3] for r in part]),np.concatenate([np.full(len(r[3]),r[2]) for r in part])
        train,X,y=group(False)
        test,T,z=group(True)
        assert not set(train)&set(test)
        for name in models:
            for seed in [42,43,44]:
                preds=predict(name,X,y,np.concatenate([T,T*.5,T*2]),seed)
                for gain,pred in zip([1.0,.5,2.0],np.split(preds,3)):
                    mat=confusion_matrix(z,pred,labels=[0,1,2,3])
                    results.append(dict(gain=gain,hold=hold,model=name,seed=seed,train=train,test=test,matrix=mat.tolist(),accuracy=float(np.mean(pred==z)),macro=float(f1_score(z,pred,average='macro')),errors=np.flatnonzero(z!=pred).tolist()))
            print(hold,name,[round(r['macro'],4) for r in results[-9::3]],flush=True)
    out=dict(versions=[platform.python_version(),np.__version__,scipy.__version__,sklearn.__version__,torch.__version__],results=results)
    tmp=here/'results.tmp'
    tmp.write_text(json.dumps(out,indent=2),'utf8')
    tmp.replace(here/'results.json')
if __name__=='__main__':run()
