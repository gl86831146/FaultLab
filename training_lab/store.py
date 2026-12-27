"""Only application-generated model artifacts are accepted; no uploaded pickles."""
from pathlib import Path
from uuid import UUID,uuid4
from threading import RLock,Lock
import json,os,io,csv,zipfile,joblib
from . import core

DIR=core.ROOT/'private/training_runs'
LOCK=RLock()
BUSY=Lock()
MAX_RUNS=100
MAX_STORAGE=512*1024*1024

def uid(run_id):
    if str(UUID(run_id))!=run_id:raise ValueError('无效训练编号。')
    return run_id
def path(run_id,suffix):return DIR/(uid(run_id)+suffix)
def load(run_id):
    p=path(run_id,'.json')
    if not p.is_file():raise FileNotFoundError('训练记录不存在。')
    r=json.loads(p.read_text('utf8'))
    if r.get('id')!=run_id:raise ValueError('训练记录编号不一致。')
    return r
def history():
    if not DIR.is_dir():return []
    rows=[]
    for p in DIR.glob('*.json'):
        try:r=load(p.stem)
        except (OSError,ValueError,TypeError,KeyError):continue
        rows.append({k:r[k] for k in ('id','created','config','algorithm_name','metrics','model_sha256','converged')})
    return sorted(rows,key=lambda r:r['created'],reverse=True)

def csv_predictions(predictions,labels,kind):
    f=io.StringIO(newline='');w=csv.writer(f)
    w.writerow(['source_id','window_start_index' if kind=='bearing' else 'row_index','true_class','predicted_class','true_label','predicted_label'])
    w.writerows((sid,idx,a,b,labels[a],labels[b]) for sid,idx,a,b in predictions)
    return f.getvalue().encode('utf-8-sig')

def save(info,model,pred):
    with LOCK:
        DIR.mkdir(parents=True,exist_ok=True)
        if len(history())>=MAX_RUNS:raise ValueError('已达到 100 条模型归档上限。')
        run_id=str(uuid4());m=path(run_id,'.joblib');p=path(run_id,'.csv');j=path(run_id,'.json')
        mt=path(run_id,'.model.tmp');pt=path(run_id,'.pred.tmp');jt=path(run_id,'.json.tmp')
        try:
            joblib.dump(model,mt,compress=3)
            pt.write_bytes(csv_predictions(pred,info['labels'],info['config']['kind']))
            if sum(f.stat().st_size for f in DIR.iterdir() if f.is_file())>MAX_STORAGE:raise ValueError('训练模型归档空间超过 512 MB。')
            r={**info,'id':run_id,'model_sha256':core.hashfile(mt),'predictions_sha256':core.hashfile(pt),
               'model_bytes':mt.stat().st_size,'prediction_bytes':pt.stat().st_size}
            jt.write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
            os.replace(mt,m);os.replace(pt,p);os.replace(jt,j)
            return r
        except BaseException:
            for f in (mt,pt,jt,m,p,j):f.unlink(missing_ok=True)
            raise

def verified_artifacts(r):
    with LOCK:
        m,p=path(r['id'],'.joblib'),path(r['id'],'.csv')
        if not m.is_file() or not p.is_file() or core.hashfile(m)!=r['model_sha256'] or core.hashfile(p)!=r['predictions_sha256']:
            raise ValueError('归档模型或预测表的 SHA-256 不一致。')
        return m,p

def recheck(run_id):
    r=load(run_id);m,p=verified_artifacts(r)
    if r['versions']['sklearn']!=core.sklearn.__version__:raise ValueError('scikit-learn 版本已变更，请重新训练。')
    if any(core.hashfile(core.ROOT/n)!=h for n,h in r['code_sha256'].items() if n in ('training_lab/core.py','signal_lab/router.py','diesel_lab/train.py','agent_lab/models.py')):
        raise ValueError('相关计算代码版本已变更，请重新训练后复核。')
    # Never load paths or pickles supplied by a request. Only the internal run artifacts.
    train,test,manifest,features,labels=core.dataset(r['config'])
    if manifest!=r['source_manifest'] or features!=r['feature_names'] or labels!=r['labels']:raise ValueError('数据、特征或标签清单已变更。')
    model=joblib.load(m)
    metrics,per,pred=core.evaluate(model,test,len(labels))
    from hashlib import sha256
    matches=metrics==r['metrics'] and per==r['per_record'] and sha256(csv_predictions(pred,labels,r['config']['kind'])).hexdigest()==r['predictions_sha256']
    return {'verified':matches,'id':run_id,'metrics':metrics,'predictions_sha256':r['predictions_sha256'],'message':'已重新加载本地模型，并对相同独立留出试验复核预测。' if matches else '复核预测与归档不同，请停止使用该模型。'}

def export(run_id):
    r=load(run_id);m,p=verified_artifacts(r)
    out=io.BytesIO()
    note='FaultLab beginner baseline. model.joblib was generated locally by scikit-learn. Only load trusted joblib artifacts in a matching environment. predictions.csv contains held-out predictions, not raw data. Recorded metrics are not deployment validation.\n'
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('training.json',json.dumps(r,ensure_ascii=False,indent=2))
        z.write(m,'model.joblib');z.write(p,'predictions.csv');z.writestr('README.txt',note)
    out.seek(0);return out
