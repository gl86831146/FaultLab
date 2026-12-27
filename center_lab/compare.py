"""Pair predictions only when source, split, feature extraction and evaluation samples agree."""
import csv,itertools,math
import numpy as np
from training_lab import core,store
from .core import uid,fail
def load_prediction(id):
    r=store.load(uid(id));_,p=store.verified_artifacts(r);labels=r['labels'];test={x['id']:x['samples'] for x in r['split'] if x['role']=='test'}
    lookup={};count={k:0 for k in test}
    col='window_start_index' if r['config']['kind']=='bearing' else 'row_index'
    with p.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);expected={'source_id',col,'true_class','predicted_class','true_label','predicted_label'}
        if set(reader.fieldnames or [])!=expected:fail('预测 CSV 字段不匹配。')
        for q in reader:
            sid=q['source_id'];i=int(q[col]);a=int(q['true_class']);b=int(q['predicted_class'])
            if sid not in test or i<0 or not (0<=a<len(labels) and 0<=b<len(labels)) or labels[a]!=q['true_label'] or labels[b]!=q['predicted_label'] or (sid,i) in lookup:
                fail('预测 CSV 划分、标签或样本编号不一致。')
            lookup[(sid,i)]=(a,b);count[sid]+=1
    if count!=test or not lookup:fail('预测 CSV 样本数与独立测试清单不一致。')
    # Compare recomputed counts to archived metrics rather than claiming a saved metric is validated.
    v=list(lookup.values());m=core.scores(np.array([a for a,b in v]),np.array([b for a,b in v]),len(labels))
    if m!=r['metrics']:fail('重新从预测 CSV 汇总的指标不一致。')
    cfg=r['config']
    return r,m,lookup
def match(a,b,aa,bb):
    reasons=[]
    if a['config']['kind']!=b['config']['kind'] or a['labels']!=b['labels']:reasons.append('诊断任务或类别空间不同')
    if a['config']['hold']!=b['config']['hold']:reasons.append('独立测试负载/试验不同')
    if sorted(a['source_manifest'],key=lambda x:x['id'])!=sorted(b['source_manifest'],key=lambda x:x['id']):reasons.append('原始数据清单或训练/测试划分不同')
    if sorted(a['split'],key=lambda x:x['id'])!=sorted(b['split'],key=lambda x:x['id']):reasons.append('划分、样本数量或类别计数不同')
    if any(a['config'].get(k)!=b['config'].get(k) for k in ('window','training_stride','schema')) or a['feature_names']!=b['feature_names']:reasons.append('窗口、特征或采样配置不同')
    if a['code_sha256']!=b['code_sha256'] or a['versions']!=b['versions']:reasons.append('计算代码或运行环境记录不同')
    if aa.keys()!=bb.keys() or any(aa[k][0]!=bb[k][0] for k in aa.keys()&bb.keys()):reasons.append('实际独立测试样本编号或真实标签不一致')
    if not a['converged'] or not b['converged']:reasons.append('存在未收敛模型')
    return reasons
def compare(ids):
    if not 2<=len(ids)<=6 or len(set(ids))!=len(ids):fail('请选择2–6份不重复的训练档案。')
    rows=[];errors=[];loaded={}
    for id in ids:
        try:
            r,m,lookup=load_prediction(id);loaded[id]=(r,lookup)
            rows.append({'id':id,'name':r['algorithm_name'],'kind':r['config']['kind'],'hold':r['config']['hold'],'window':r['config']['window'],
                         'test_records':[x['id'] for x in r['split'] if x['role']=='test'],'metrics':m,'converged':r['converged'],'verification':'prediction_csv_hash_and_metrics_match'})
        except Exception as e:
            errors.append({'id':id,'error':str(e.detail) if hasattr(e,'detail') else str(e)[:250]})
    pairs=[]
    for a,b in itertools.combinations(ids,2):
        if a not in loaded or b not in loaded:pairs.append({'a':a,'b':b,'comparable':False,'reasons':['至少一份预测归档未通过检查']});continue
        ar,aa=loaded[a];br,bb=loaded[b];reasons=match(ar,br,aa,bb)
        pair={'a':a,'b':b,'comparable':not reasons,'reasons':reasons}
        if not reasons:
            v=[(aa[k][0]==aa[k][1],bb[k][0]==bb[k][1]) for k in aa]
            pair['paired']={'n':len(v),'both_correct':sum(x and y for x,y in v),'only_a':sum(x and not y for x,y in v),'only_b':sum(not x and y for x,y in v),'both_wrong':sum(not x and not y for x,y in v)}
        pairs.append(pair)
    return {'rows':rows,'pairs':pairs,'errors':errors,'note':'按已保存预测 CSV 重算指标并对齐样本；不加载模型或重新训练。不同工况/划分仅展示各自结果，不作优劣排名。同一记录的窗口存在相关性，本工具不进行显著性检验。'}
