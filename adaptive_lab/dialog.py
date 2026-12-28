"""Task-scoped follow-ups. Never rewrite an archived experimental run."""
import json
import os
import re
from threading import Lock
from fastapi import APIRouter, HTTPException, Form, Header
from workflow_lab import router as w
from answer_lab import generation
import routes
from . import policy
from .router import record

router = APIRouter(prefix='/adaptive/dialog')
lock = Lock()
pending = set()


def read(run_id):
    with w.LOCK:
        r = record(run_id)
    if r['id'] != run_id or r['adaptive']['status'] not in ('complete','needs_review'):
        raise HTTPException(409,'请先完成当前任务。')
    steps = r['steps'] + r['adaptive']['extras']
    if any(s['state']=='done' and not policy.verified(s,w.digest) for s in steps):
        raise HTTPException(409,'证据摘要校验未通过，请核对原始档案。')
    path = w.DIR / 'dialogs' / (run_id+'.json')
    data = {'run_id':run_id,'archive':w.digest(r),'turns':[]}
    if path.exists():
        try:
            saved = json.loads(path.read_text('utf8'))
            checksum = saved.pop('checksum')
            if (w.digest(saved)!=checksum or saved['archive']!=data['archive']
                    or saved['run_id']!=run_id or not isinstance(saved['turns'],list)):
                raise ValueError
            data = saved
        except (ValueError,KeyError,TypeError,AttributeError,OSError):
            raise HTTPException(409,'任务或对话档案有变化，已停止复用，请核对备份。')
    return r,path,data


@router.get('/{run_id}')
def fetch(run_id:str,x_local:str=Header('')):
    w.local(x_local)
    with lock:
        return read(run_id)[2]


def topic(q,turns):
    if re.search('怎么算|这意味着',q) and turns and not re.search('模型|信号|RMS|异常',q):return turns[-1]['topic']
    for name,words in [('next','下一步|怎么办|建议|怎么验证|如何验证'),('review','复核|局限|风险|可靠|可信|复查原因'),
                       ('refs','论文|文献|出处|资料|参考|检索'),('signal','信号|振动|rms|异段|波形|频谱|包络|采样|均方根'),
                       ('model','模型|预测|占比|准确率|分类|置信|异常比例'),('summary','总结|概括|结论|诊断结果|汇报|依据')]:
        if re.search(words,q,re.I):
            return name
    if turns and re.search('它|这个|刚才|上述|上轮|上一|为什么|继续|具体|展开|详细|解释|这意味着|再说|那',q):
        return turns[-1]['topic']
    return 'other'


def explain(r,t):
    o = policy.inspect(r,w.digest)
    final = policy.conclusion(r,o)
    sections = {}
    for s in r['steps']+r['adaptive']['extras']:
        if s['state']!='done':continue
        k = s['tool']
        line = '['+s['evidence_id']+'] '
        if k=='model':
            line += '；'.join(f"{v['label']}占 {v['share']:.1%}（共 {v['count']} 个窗口）" for v in o['model_votes'])
            if 'anomaly_share' in o:line+=f"异常预测占 {o['anomaly_share']:.1%}。"
            line += '预测分布混合，需核对工况。' if o['model_mixed'] else '多数预测较集中。'
            line += '占比描述这条记录的预测分布，不能当作准确率或故障概率。'
        elif k=='signal':
            x=s['output']
            rms=o.get('check_rms' if s.get('action')=='signal_check' else 'signal_rms')
            line+=f"从第 {x.get('start',0)} 点起取 {x['count']} 点（起点从 0 计）"
            if rms is not None:line+=f"，RMS 为 {rms:.5g} {r['channel'].get('unit','')}"
            line+='。'
            if s.get('action')=='signal_check' and 'rms_ratio' in o:line+=f"复查段与首段的 RMS 比值为 {o['rms_ratio']}。"
        else:
            line+=f"原任务检索命中 {len(s['output'].get('hits',[]))} 个片段。"
        sections.setdefault(k,[]).append(line)
    if 'signal' in sections:
        sections['signal'].append('RMS 表示均方根，反映该段整体幅值。'+final['limitations'][-1])
    if t in ('model','signal','refs'):
        return '\n'.join(sections.get(t,['本任务没有该项可用证据。']))
    if t=='other':
        return '本地模式未识别这个问题。可以追问信号、模型分布、复核理由、文献或下一步，也可单独授权 DeepSeek。'
    lines=[v for group in sections.values() for v in group]
    if t=='next':
        lines=['先核对转速、负载和轴承几何参数，再对照包络谱与理论特征频率。' if r['source']['kind']=='bearing'
               else '先按时间对齐异常段、转速和负载，检查传感器缺失及工况切换，再用独立试验复核。']
        if o['ref_documents']<2 and 'refs' in r['adaptive']['allowed']:lines.append('补充同类工况的文献，再核对检测方法。')
    return '\n'.join(lines+final['issues']+[final['message'],final['limitations'][-1]])


@router.post('')
def ask(run_id:str=Form(...),question:str=Form(...),revision:int=Form(...),
        consent:str=Form(''),x_local:str=Header('')):
    w.local(x_local)
    q=question.strip()
    if not 1<=len(q)<=500:raise HTTPException(400,'请输入 1 至 500 字。')
    with lock:
        r,path,data=read(run_id)
        turns=data['turns']
        if revision!=len(turns) or run_id in pending:
            raise HTTPException(409,'对话已更新或正在回答，请重新查看任务。')
        pending.add(run_id)
    try:
        t=topic(q,turns)
        answer=explain(r,t)
        mode='本地证据'
        hits=[]
        if t=='refs' or consent=='1':
            if 'refs' not in r['adaptive']['allowed']:
                raise HTTPException(400,'本任务未允许文献检索。请使用综合诊断或文献任务。')
            params=w.params_for(r,'refs')
            params['q']=' '.join([params['kind'],q,turns[-1]['question'][:90] if turns else '',r['question'][:100]])[:480]
            hits=w.call_tool('refs',params)['hits'][:5]
            answer+='\n本轮补充检索命中 '+str(len(hits))+' 个片段，需核对原文。'
            if consent=='1' and hits:
                if routes.offline or not routes.key():raise HTTPException(503,'DeepSeek 未配置，请使用本地模式。')
                context='任务 '+r['question'][:80]+'\n'+explain(r,'summary')[:260]
                for turn in turns[-2:]:
                    context+='\n前问 '+turn['question'][:40]+' 前答 '+turn['answer'][:68]
                try:
                    result=generation.generate(q,hits,context[:600],routes.key())
                    answer=result['answer']
                    mode='DeepSeek · 请核对引用'
                except Exception as exc:
                    raise HTTPException(502,routes.remote_error(exc)+'。本轮未保存，请核对后重试。')
            elif consent=='1':answer+='没有可引用的文献，本轮未调用 DeepSeek。'
        if mode=='本地证据' and turns and re.search('为什么|继续|具体|展开|详细|这意味着|怎么算|再说|那它|刚才|上一轮',q):
            o=policy.inspect(r,w.digest)
            previous=turns[-1]
            detail=''
            if t=='model' and o['model_ok']:
                if o['model_votes']:
                    detail='各组预测分别按窗口计票。最大类别占比低于 75% 或不同组的多数类别不一致时触发复核。'
                    for step in r['steps']:
                        if step['tool']=='model':
                            detail+='各类别的窗口计数为 '+ '；'.join(str(row[0])+' '+ ' / '.join(map(str,row[1:])) for row in step['output']['rows'])+'。'
                elif 'anomaly_share' in o:
                    detail='异常占比等于异常预测数除以总预测数。10% 至 90%（含边界）会触发混合状态复核。'
                detail+='这些界限是初步筛查规则，评估准确率还需要独立标注的测试集。'
            elif t=='signal':
                detail='RMS 的计算是将各采样值平方后求平均，再开平方。'
                if 'rms_ratio' in o:detail+='这里用复查段 RMS 除以首段 RMS；比值超出 2/3 至 1.5 时提示检查工况。'
            elif t=='next':
                detail='把同一试验的所有窗口留在同一组，先划分训练与测试组，再做标准化和训练，避免相邻窗口泄漏。'
            elif t in ('review','summary'):
                detail='复核关注模型分布、信号质量与文献覆盖。'+('该记录触发了混合预测检查。' if o['model_mixed'] else '多个窗口来自同一记录，不能据此推断跨设备效果。')
            answer='接着上一轮「'+previous['question'][:60]+'」\n'+detail+'\n'+answer
        if mode=='本地证据' and re.search('刚才问|上轮问|上一轮问|第[0-9]+轮问',q):
            match=re.search('第([0-9]+)轮',q)
            n=int(match[1]) if match else len(turns)
            answer=f"第 {n} 轮的问题是「{turns[n-1]['question']}」" if 1<=n<=len(turns) else '没有找到这一轮记录。' 
        turns.append(dict(question=q,answer=answer,topic=t,mode=mode,time=w.now(),
                          refs=[dict(title=h.get('title') or h.get('name'),page=h.get('page'),text=h.get('text','')[:450]) for h in hits]))
        with lock:
            if read(run_id)[2]['archive']!=data['archive']:raise HTTPException(409,'任务已变化。')
            path.parent.mkdir(exist_ok=True)
            temp=path.with_suffix('.tmp')
            temp.write_bytes(w.canonical(dict(data,checksum=w.digest(data))))
            os.replace(temp,path)
        return data
    finally:
        with lock:pending.discard(run_id)
