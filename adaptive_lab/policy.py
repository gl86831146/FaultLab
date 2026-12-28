"""Deterministic evidence assessment, not medical/industrial confidence calibration."""
from math import isfinite

VERSION='evidence-loop-v2.0'
BUDGET=5
NAMES={'signal':'信号分析','model':'模型诊断','refs':'文献检索','signal_check':'异段信号复查','refs_retry':'改写检索词'}
ALLOWED={'diagnosis':['signal','model','refs'],'signal':['signal'],'literature':['refs']}

def verified(s,digest):
    try:return s['state']=='done' and digest(s['output'])==s['summary_sha256']
    except (KeyError,ValueError,TypeError):return False

def inspect(r,digest):
    """Only measured summaries, never the public ground-truth label or comparison."""
    a=r['adaptive'];steps={s['tool']:s for s in r['steps']}
    extras={s['action']:s for s in a['extras']}
    sig=steps.get('signal',{});mod=steps.get('model',{});refs=steps.get('refs',{})
    s=sig['output'] if verified(sig,digest) else None
    m=mod['output'] if verified(mod,digest) else None
    ref=refs['output'] if verified(refs,digest) else None
    obs={'signal_ok':s is not None,'model_ok':m is not None,'refs_ok':ref is not None,'ref_count':0,'ref_documents':0,
         'model_mixed':False,'model_votes':[],'segment_available':False,'vmd_converged':None,'timed':None,'segment_check_ok':False}
    if s:
        obs.update(segment_available=s.get('total',0)-s.get('count',0)>=512,timed=bool(s.get('timed')),
                   vmd_converged=s['vmd']['converged'] if s.get('vmd') else None,signal_count=s.get('count'),signal_total=s.get('total'))
        obs['signal_rms']=next((float(v) for k,v in s.get('stats',[]) if k=='RMS' and isinstance(v,(int,float)) and isfinite(v)),None)
    if m:
        rows=m.get('rows',[])
        if r['source']['kind']=='bearing':
            for j in range(1,max((len(row) for row in rows),default=1)):
                vals=[(str(row[0]),int(row[j])) for row in rows if len(row)>j and isinstance(row[j],(int,float))]
                total=sum(n for _,n in vals)
                if total>0:
                    label,n=max(vals,key=lambda x:x[1]);obs['model_votes'].append({'label':label,'share':round(n/total,4),'count':total})
            votes=obs['model_votes']
            obs['model_mixed']=not votes or min(v['share'] for v in votes)<.75 or len({v['label'] for v in votes})>1
        else:
            counts=[int(row[1]) for row in rows if len(row)>1 and isinstance(row[1],(int,float))]
            if len(counts)==2 and sum(counts)>0:
                ratio=counts[1]/sum(counts);obs['anomaly_share']=round(ratio,4);obs['model_mixed']=.10<=ratio<=.90
            else:obs['model_mixed']=True
    hits=list(ref.get('hits',[])) if ref else []
    retry=extras.get('refs_retry',{})
    if verified(retry,digest):
        hits+=retry['output'].get('hits',[]);obs['refs_ok']=True
    pages={(x.get('name') or x.get('title'),x.get('page')) for x in hits if isinstance(x,dict)}
    obs['ref_count']=len(pages);obs['ref_documents']=len({x[0] for x in pages if x[0]})
    check=extras.get('signal_check',{})
    if verified(check,digest):
        so=check['output'];obs['segment_check_ok']=True;obs['check_count']=so.get('count');obs['check_start']=so.get('start')
        rms=next((float(v) for k,v in so.get('stats',[]) if k=='RMS' and isinstance(v,(int,float)) and isfinite(v)),None)
        obs['check_rms']=rms
        if obs.get('signal_rms') not in (None,0) and rms is not None:
            obs['rms_ratio']=round(rms/obs['signal_rms'],4)
    return obs

def choices(r,o):
    a=r['adaptive'];used={s['tool'] for s in r['steps']};extra={s['action'] for s in a['extras']}
    remaining=[k for k in a['allowed'] if k not in used]
    # Results determine priority; failed tools never loop endlessly.
    if remaining:
        if a.get('memory'):
            order=[k for k in a['memory']['order'] if k in remaining]
            if o['model_mixed'] and 'signal' in remaining:
                return [('signal','本次模型结果需要复核，优先检查实际信号。')]
            if order:
                return [(k,'参考历史任务 '+a['memory']['id'][:8]+' 的顺序，重新计算当前证据。') for k in order]
        if not used:
            order=['model','signal','refs'] if a['goal']=='diagnosis' else a['allowed']
            return [(k,'开始获取任务所需的首项证据。') for k in order if k in remaining]
        if 'model' in used and o['model_mixed'] and 'signal' in remaining:
            return [('signal','预测分布混合或模型多数不一致，优先观察实际信号。')]
        if 'signal' in used and 'model' in remaining:
            return [('model','已获得数值信号证据，补充独立模型预测。')]+([('refs','补充对应领域的文献方法证据。')] if 'refs' in remaining else [])
        if 'model' in used and 'signal' in remaining:
            return [('signal','模型已有候选结果，补充实际信号证据，不依据数据标签。')]+([('refs','先检索模型解释所需的文献。')] if 'refs' in remaining else [])
        return [(k,'补齐目标范围中的证据。') for k in remaining]
    # Review measured results, and allow at most one distinct follow-up for each tool.
    if 'signal' in a['allowed'] and o['signal_ok'] and o['segment_available'] and 'signal_check' not in extra:
        if o['model_mixed'] or o['vmd_converged'] is False:
            return [('signal_check','模型窗口分布混合或 VMD 未收敛，改用不同的非重叠信号区段复查。')]
        if a.get('memory',{}).get('check_segment'):
            return [('signal_check','历史任务曾复查其他区段，本次独立计算以便核对。')]
    if 'refs' in a['allowed'] and 'refs_retry' not in extra and o['ref_documents']<2:
        original=next((s for s in r['steps'] if s['tool']=='refs'),{})
        if original.get('http_status')==409:return []
        if original.get('state') in ('error','interrupted'):
            return [('refs_retry','首次检索未取得证据，使用领域术语进行一次本地补查。')]
        return [('refs_retry','命中的独立文献不足两篇，使用领域术语改写检索式。')]
    return []

def conclusion(r,o):
    a=r['adaptive'];issues=[]
    for k in a['allowed']:
        if not o[{'signal':'signal_ok','model':'model_ok','refs':'refs_ok'}[k]]:
            issues.append(NAMES[k]+'未取得可校验结果')
    if 'signal' in a['allowed'] and o['vmd_converged'] is False:issues.append('原始 VMD 未收敛，不把模态解释作为可靠诊断依据')
    if 'model' in a['allowed'] and o['model_mixed']:
        issues.append('模型窗口/状态分布混合，不等同于已识别具体故障；需要进一步核对')
    if 'refs' in a['allowed'] and o['ref_documents']<2:issues.append('独立文献命中不足两篇，不能宣称文献已充分支持诊断')
    if o.get('rms_ratio') is not None and (o['rms_ratio']>1.5 or o['rms_ratio']<2/3):
        issues.append('异段 RMS 差异较大（启发式比值界限），需检查工况和时段')
    if any(s['state']!='done' for s in a['extras']):issues.append('存在失败或中断的补充工具')
    if a.get('recovery'):issues.append('任务曾中断并仅本地恢复；请核对未完成动作及保留的证据。')
    limitations=['这里只检查证据覆盖、校验及启发式一致性，不是经校准的故障置信度。','同一公开试验记录的多个窗口不等于多个独立设备；不能外推工业现场。']
    if r['source']['kind']=='diesel':limitations.append('非等间隔柴油机时序仅作趋势和统计；异常模型不定位具体零件。')
    else:limitations.append('没有真实轴承几何和转速参数时，不将谱峰直接认定为故障特征频率。')
    return {'status':'needs_review' if issues else 'complete','observations':o,'issues':issues,'limitations':limitations,
            'message':'需要人工复核，已保存现有证据。' if issues else '已完成本任务的证据采集与完整性检查；结论仍需科研人员核验。'}
