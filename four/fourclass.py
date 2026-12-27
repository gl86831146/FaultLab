from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample_poly
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report,confusion_matrix
from experiment_v2 import features, read

base=Path(__file__).resolve().parent
def run(folder):
    hashes=json.loads((base/'hashes.json').read_text())
    rows=[]; seen=set()
    for y,start in enumerate([97,105,118,130]):
        for h in range(4):
            i=start+h
            path=(folder if y else base/'normal')/f'{i}.mat'
            raw=path.read_bytes()
            if sha256(raw).hexdigest()!=hashes[str(i)]:raise ValueError(f'{i}.mat 文件与验证版本不一致')
            if y:
                code,x=read(raw)
                if code!=i:raise ValueError(i)
            else:
                key=f'X{i:03}_DE_time'
                x=loadmat(path,variable_names=[key])[key].ravel().astype(float)
                x=resample_poly(x,1,4)
            digest=sha256(x.tobytes()).digest()
            if digest in seen or not np.isfinite(x).all():raise ValueError(i)
            seen.add(digest)
            rows.append((h,i,y,features(x)))
    folds=[]
    for hold in range(4):
        def group(test):
            subset=[(i,y,f) for h,i,y,f in rows if (hold==h)==test]
            return [i for i,y,f in subset],np.vstack([f for i,y,f in subset]),np.concatenate([np.full(len(f),y) for i,y,f in subset])
        train,X,Y=group(False)
        test,A,B=group(True)
        model=RandomForestClassifier(n_estimators=120,class_weight='balanced',random_state=42,n_jobs=1)
        pred=model.fit(X,Y).predict(A)
        stats=classification_report(B,pred,output_dict=True,zero_division=0)
        folds.append(dict(labels=['正常','内圈','滚动体','外圈（6 点）'],hold=hold,train=train,test=test,
            counts=[np.bincount(t).tolist() for t in (Y,B)],matrix=confusion_matrix(B,pred).tolist(),
            accuracy=stats['accuracy'],macro=stats['macro avg']['f1-score'],per_class=[stats[str(i)] for i in range(4)]))
    return folds
