from experiment_v2 import evaluate, read, codes
from pathlib import Path
import json, hashlib
here=Path(__file__).resolve().parent/'cwru_lab'

def dataset():
    records=[];manifest=[]
    for code in sorted(codes):
        raw=(here/'data'/f'{code}.mat').read_bytes()
        i,x=read(raw)
        if i!=code: raise ValueError('编号不一致')
        records.append((i,x))
        manifest.append(dict(id=i,source=f'https://engineering.case.edu/sites/default/files/{code}.mat',samples=len(x),windows=len(x)//2048,sha256=hashlib.sha256(raw).hexdigest()))
    return records,manifest

def run():
    records,manifest=dataset()
    folds=[evaluate(records,h) for h in range(4)]
    return dict(files=manifest,results=folds,mean=sum(r['accuracy'] for r in folds)/4,macro=sum(r['macro'] for r in folds)/4)
if __name__=='__main__':
    r=run()
    (here/'benchmark.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf8')
    print(r['mean'],r['macro'],sum(x['windows'] for x in r['files']))
    for f in r['results']: print(f['hold'],f['accuracy'],f['macro'],f['matrix'])
