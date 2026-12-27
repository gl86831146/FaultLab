"""Use only this application's trained artifacts, and only their held-out records."""
import csv,io,joblib,platform
from hashlib import sha256
import numpy as np
import scipy
from threadpoolctl import threadpool_limits
from . import core,store

def snapshot(r,source):
    cfg=r['config'];rows=r['split']
    match=[s for s in rows if s['id']==source]
    if len(match)!=1:raise ValueError('该记录不在模型数据清单。')
    selected=match[0]
    if selected['role']!='test' or selected['group'] in {s['group'] for s in rows if s['role']=='train'}:
        raise ValueError('该记录或同组记录曾用于训练，禁止作为独立测试调用。')
    if not r['converged']:raise ValueError('模型未收敛，不能用于科研 Agent。')
    if cfg['kind']=='bearing' and not source.startswith('cwru-') or cfg['kind']=='diesel' and not source.startswith('marine-'):
        raise ValueError('模型与数据类型不匹配。')
    return {'id':r['id'],'created':r['created'],'name':r['algorithm_name'],'config':cfg,'model_sha256':r['model_sha256'],
            'predictions_sha256':r['predictions_sha256'],'source':source,'source_role':'test','group':selected['group'],
            'test_samples':selected['samples'],'training_records':sum(s['role']=='train' for s in rows),
            'test_records':sum(s['role']=='test' for s in rows),'versions':r['versions'],'code_sha256':r['code_sha256']}

def compatible(source):
    result=[]
    with store.LOCK:
        for b in store.history():
            try:
                r=store.load(b['id']);s=snapshot(r,source)
                # No pickle deserialization while browsing the catalog.
                check_versions(r)
                if not store.path(r['id'],'.joblib').is_file() or not store.path(r['id'],'.csv').is_file():continue
                result.append(s)
            except (ValueError,KeyError,TypeError,OSError):continue
    return result

def check_versions(r):
    current={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':core.sklearn.__version__}
    if r['versions']!=current:raise ValueError('训练环境版本已变化，请重新训练。')
    required=('training_lab/core.py','signal_lab/router.py','diesel_lab/train.py','agent_lab/models.py')
    if set(r['code_sha256'])!=set(required) or any(core.hashfile(core.ROOT/n)!=r['code_sha256'][n] for n in required):
        raise ValueError('训练相关代码版本已变化，请重新训练。')
    c=r['config']
    expected=core.config(c['kind'],c['algorithm'],c['hold'],c['window'] or 2048,c['trees'] or 120,c['c'] or 1,c['seed'])
    if expected!=c:raise ValueError('训练配置校验失败。')

def prepare(run_id,source):
    with store.LOCK:
        r=store.load(run_id);s=snapshot(r,source);check_versions(r)
        store.verified_artifacts(r)
    return s

def predict(s):
    # Source, exact model identity and hashes are pinned at experiment start.
    with store.LOCK:
        r=store.load(s['id'])
        if snapshot(r,s['source'])!=s:raise ValueError('模型归档元数据和实验计划不一致。')
        check_versions(r)
        mp,pp=store.verified_artifacts(r)
        raw=mp.read_bytes();pred_raw=pp.read_bytes()
        if sha256(raw).hexdigest()!=s['model_sha256'] or sha256(pred_raw).hexdigest()!=s['predictions_sha256']:
            raise ValueError('模型文件或留出预测文件校验失败。')
    train,test,manifest,features,labels=core.dataset(r['config'])
    if manifest!=r['source_manifest'] or features!=r['feature_names'] or labels!=r['labels'] or core.split_summary(train+test,len(labels))!=r['split']:
        raise ValueError('数据、特征或独立划分已变化。')
    selected=next((x for x in test if x['id']==s['source']),None)
    if selected is None or selected['group']!=s['group']:raise ValueError('该数据不属于模型独立留出集。')
    # Only read the hash-verified bytes generated in the local training registry.
    model=joblib.load(io.BytesIO(raw))
    with threadpool_limits(limits=1):
        actual=selected['y'];p=model.predict(selected['X']).astype(int)
    expected=[(int(v['window_start_index'] if r['config']['kind']=='bearing' else v['row_index']),int(v['true_class']),int(v['predicted_class']))
              for v in csv.DictReader(io.StringIO(pred_raw.decode('utf-8-sig'))) if v['source_id']==s['source']]
    received=[(int(i),int(a),int(b)) for i,a,b in zip(selected['index'],actual,p)]
    if expected!=received:raise ValueError('重新加载后的预测与原始留出预测不一致。')
    m=core.scores(actual,p,len(labels))
    old=next((v for v in r['per_record'] if v['id']==s['source']),None)
    if old is None or any(old[k]!=v for k,v in m.items()):raise ValueError('独立测试指标与训练归档不一致。')
    cfg=s['config'];kind=cfg['kind'];count=len(p);counts=np.bincount(p,minlength=len(labels)).tolist()
    name='随机森林' if cfg['algorithm']=='rf' else '线性 SVM'
    correct=int((actual==p).sum());method=name+' · 本地已训练模型'
    role='完整 '+s['group']+' 留出；所选记录及同组数据未用于训练'
    artifact={**s,'replay':'verified','record_metrics':m}
    if kind=='bearing':
        winner=int(np.argmax(counts));title='模型多数窗口倾向于'+labels[winner] if counts[winner]>count/2 else '模型未形成多数类别'
        stats=[['采样点',str(selected['raw_count'])],['完整窗口',str(count)],['窗口长度',str(cfg['window'])]]
        heads=['预测类别','窗口数'];rows=[[label,int(n)] for label,n in zip(labels,counts)]
        comparison={'label':labels[int(actual[0])],'source':s['source'],'heads':['模型','正确窗口','总窗口'],
                    'rows':[[name,correct,count]],'text':f'该留出记录正确 {correct}/{count} 窗（{correct/count:.2%}），实际预测与训练归档完全一致。',
                    'tip':'只表示同一留出记录上的窗口分类表现，不是新设备泛化验证。'}
        detail=f'用训练时相同的 {cfg["window"]} 点不重叠窗口特征；尾部 {selected["discarded"]} 点未分类。未重新拟合模型。'
        note=r['limitation'];device='轴承'
    else:
        n=counts[1];title=f'模型标出 {n} 个异常点' if n else '本次模型未标出异常点'
        stats=[['采样点',str(count)],['异常点占比',f'{n/count:.2%}'],['测量通道',str(len(features))]]
        heads=['预测状态','样本数'];rows=[[labels[i],int(v)] for i,v in enumerate(counts)]
        tn,fp,fn,tp=np.asarray(m['matrix']).ravel().tolist()
        rr=tp/(tp+fn) if tp+fn else None;fr=fp/(fp+tn) if fp+tn else None
        fmt=lambda v:'无对应样本' if v is None else f'{v:.2%}'
        comparison={'label':selected['name'],'source':s['source'],'heads':['真实标签','预测正常','预测异常'],
                    'rows':[['正常',tn,fp],['异常',fn,tp]],'text':f'异常召回率 {fmt(rr)}；正常误报率 {fmt(fr)}。预测与训练归档完全一致。',
                    'tip':'故障场景来自数据集；模型仅区分正常、异常，不识别具体部件。'}
        detail='使用训练时相同的 25 项测量值及保存的预处理器，完整留出试验逐点预测；未重新拟合模型。'
        note=r['limitation'];device='柴油机'
    summary='；'.join([title,method,role,detail,comparison['text'],note])
    return {'device':device,'source':s['source'],'title':title,'method':method,'split':role,'stats':stats,'heads':heads,'rows':rows,
            'detail':detail,'note':note,'comparison':comparison,'summary':summary,'hits':[],'model_artifact':artifact}
