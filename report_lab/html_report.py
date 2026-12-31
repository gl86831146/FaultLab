"""Escaped, self-contained, print-friendly research reports."""
import base64,html,json
from .evidence import verified_step
from . import charts

STATE={'verified':'摘要校验一致','mismatch':'摘要校验失败，不采用','waiting':'未执行','running':'执行中','done':'完成','error':'失败','interrupted':'中断','not_run':'未选择'}
REPLAY={'verified':'原始文件及完整计算结果校验一致，图表按归档参数复算。','source_changed':'原始文件或 ZIP 成员校验不一致，未生成信号图。','result_changed':'复算完整结果与历史校验值不同，未生成信号图。','input_mismatch':'归档参数不一致，未生成信号图。','replay_failed':'复算失败，未生成信号图。','not_run':'本次未执行信号分析。','mismatch':'信号摘要校验失败，未生成信号图。','error':'信号工具执行失败，未生成信号图。','waiting':'信号工具尚未运行。','running':'信号工具正在运行。','interrupted':'信号工具执行中断。'}
PLANNER={'adaptive-tools':'DeepSeek 多轮工具调用','adaptive-local':'本地证据闭环','adaptive-deepseek':'本地闭环 + DeepSeek 决策','deepseek':'DeepSeek 智能规划','local':'本地规则规划','manual':'手动指定工具'}
TOOLS={'signal':'信号处理','model':'诊断模型','refs':'RAG 文献检索'}
CSS="""
@page{size:A4;margin:17mm 15mm}
*{box-sizing:border-box}body{margin:0;background:#f0f4f5;color:#18323d;font:14px/1.75 "Microsoft YaHei","Segoe UI",sans-serif}
main{max-width:900px;background:white;margin:22px auto;padding:32px 42px;border:1px solid #e2eaec}
header{border-bottom:3px solid #087e88;padding-bottom:14px;margin-bottom:16px}
header small{color:#4b6572;font-weight:600;letter-spacing:.03em}h1{font-size:27px;line-height:1.35;margin:7px 0 8px}h2{font-size:18px;margin:24px 0 10px;padding-bottom:6px;border-bottom:1px solid #dce7ea;color:#116870}h3{font-size:15px;margin:15px 0 7px;color:#174a55}p{margin:7px 0;overflow-wrap:anywhere}
small,.sub{font-size:12px;color:#56717e}.notice{border-left:4px solid #ad6b35;background:#fff8ed;padding:10px 14px;margin:12px 0}.good{border-left:4px solid #138173;background:#eef8f5;padding:10px 14px}.chip{color:#137367;background:#e7f5f2;padding:3px 7px;border-radius:5px;font-size:12px}
table{border-collapse:collapse;width:100%;margin:9px 0 14px;font-size:12px;table-layout:auto}th,td{text-align:left;border-bottom:1px solid #dce7ea;padding:7px 8px;vertical-align:top;overflow-wrap:anywhere}th{background:#eef5f6;color:#244b56;font-weight:650}td:first-child{color:#274e5a}.wrap{overflow-x:auto}tr{break-inside:avoid}
figure{margin:14px 0;break-inside:avoid;border:1px solid #dbe5e7;border-radius:7px;padding:12px}figure img{display:block;width:100%;height:auto;max-height:720px;object-fit:contain}figcaption{margin:6px 2px;font-size:12px;color:#4e6973}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f8f9;border:1px solid #dce7ea;padding:10px;font-size:11px;max-width:100%;font-family:Consolas,monospace}details{margin:12px 0}summary{cursor:pointer;color:#16736c;font-weight:600}
.ref{border-bottom:1px solid #e2ecee;padding:7px 0}.ref b{color:#175963}.ref p{font-size:12px;color:#48616b}.hash{font:11px/1.6 Consolas,monospace;overflow-wrap:anywhere}
footer{border-top:1px solid #dce5e7;margin-top:22px;padding-top:8px;color:#627b86;font-size:12px}
@media(max-width:680px){main{margin:0;padding:15px;border:0}h1{font-size:23px}table{font-size:11px}th,td{padding:5px}}
@media print{body{background:white}main{padding:0;margin:0;border:0;max-width:none}h1,h2,h3{break-after:avoid}figure{break-inside:avoid;padding:7px}table{font-size:11px}thead{display:table-header-group}.notice,.good{print-color-adjust:exact;-webkit-print-color-adjust:exact}th{print-color-adjust:exact;-webkit-print-color-adjust:exact}details{display:block}footer{break-inside:avoid}}
"""
def e(v):return html.escape('—' if v is None else str(v),quote=True)
def fmt(v):
    if v is None:return '—'
    return format(v,'.6g') if isinstance(v,float) else str(v)
def rate(v):return '—' if v is None else f'{100*v:.2f}%'
def table(head,rows):
    return '<div class="wrap"><table><thead><tr>'+''.join('<th>'+e(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(fmt(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def p(v,cls=''):return '<p'+(' class="'+cls+'"' if cls else '')+'>'+e(v)+'</p>'
def heading(v,level=2):return f'<h{level}>'+e(v)+f'</h{level}>'
def pre(v):return '<pre>'+e(json.dumps(v,ensure_ascii=False,indent=2))+'</pre>'
def figures(items):
    return ''.join('<figure><img alt="'+e(x['title'])+'" src="data:image/png;base64,'+base64.b64encode(x['png']).decode('ascii')+'"><figcaption><b>'+e(x['title'])+'</b> · '+e(x['caption'])+'</figcaption></figure>' for x in items)
def doc(title,sub,content):
    return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+'</title><style>'+CSS+'</style></head><body><main><header><small>FAULTLAB · RESEARCH REPORT</small><h1>'+e(title)+'</h1>'+p(sub,'sub')+'</header>'+''.join(content)+'<footer>FaultLab 本地科研分析 · 数据集实验不等同于现场设备诊断；报告不是发表级模型泛化验证。</footer></main></body></html>'
def refs(content,hits,prefix):
    if not hits:content.append(p('未检索到原文。'));return
    for i,h in enumerate(hits,1):
        content.append('<div class="ref"><b>'+e(f'[{prefix}-{i}] {h.get("title") or h.get("name")} · PDF 第 {h.get("page")} 页')+'</b>'+p(h.get('name',''),'sub')+p(h.get('text',''))+'</div>')
def research_report(r,replay,state,items):
    src=r['source'];device='轴承' if src['kind']=='bearing' else '柴油机'
    content=[heading('一、实验信息'),table(['项目','记录'],[
      ('任务',r['question']),('实验 ID',r['id']),('执行时间',r['created']),('数据集记录',src['id']),('公开标签（非模型预测）',src['label']),
      ('规划方式',PLANNER.get(r['planner']['type'],r['planner']['type'])),('模型规划版本',r['planner'].get('model') or '不适用'),('信号通道',(r.get('channel') or {}).get('label') or '不适用')])]
    content.append(heading('二、工具执行与证据校验'))
    rows=[]
    for step in r['steps']:
        _,status=verified_step(r,step['tool'])
        rows.append([step['evidence_id'],TOOLS[step['tool']],STATE.get(status,status),fmt(step.get('seconds'))+' s' if step.get('seconds') is not None else '—',step.get('error') or step.get('finished') or '—'])
    content.append(table(['证据','工具','状态','耗时','执行信息'],rows))
    sig,ss=verified_step(r,'signal');mod,ms=verified_step(r,'model');ref,rs=verified_step(r,'refs')
    content.append(heading('三、实测信号分析'))
    content.append(p(REPLAY.get(state,'信号图未生成。'),'good' if state=='verified' else 'notice'))
    if ss=='verified':
        o=sig['output'];content.append(p(o['meta']['note']))
        content.append(table(['项目','数值'],[['实际通道',o['meta']['channel']],['单位',o['meta']['unit']],['起点（从 0 计）',o['start']],['片段点数',o['count']],['全记录点数',o['total']],['采样率 Hz',o['fs']],['相邻时间间隔 s',' / '.join(fmt(x) for x in o['interval']) if o.get('interval') else '等间隔'],['FFT 频率分辨率 Hz',o.get('resolution')]]))
        content.append(table(['时域统计量','数值'],o['stats']))
        for k,label in [('fft','FFT 主要谱峰'),('envelope','包络谱主要谱峰')]:
            if k in o:content.extend([heading(label,3),table(['频率 Hz','幅值 '+o['meta']['unit']],o[k]['peaks'])])
        if o.get('vmd'):content.append(p('VMD：'+('收敛' if o['vmd']['converged'] else '未收敛')+'；中心频率 '+', '.join(fmt(v) for v in o['vmd']['centers'])+' Hz；残差 RMS '+fmt(o['vmd']['residual_rms'])))
    content.append(figures([x for x in items if not x['name'].startswith('model_')]))
    content.append(heading('四、模型结果与公开标签对照'))
    if ms=='verified':
        o=mod['output'];content.extend([p(o['title'],'good'),p(o['method']+'；'+o['split']),table(['指标','数值'],o['stats']),table(o['heads'],o['rows']),p(o['detail']),p(o['note'],'notice')])
        if o.get('model_artifact'):
            a=o['model_artifact'];content.extend([heading('已训练模型与执行时校验',3),table(['项目','记录'],[
              ['模型训练档案 ID',a['id']],['模型 SHA-256',a['model_sha256']],['留出预测 SHA-256',a['predictions_sha256']],['测试组',a['group']],['训练配置',json.dumps(a['config'],ensure_ascii=False)],['预测复核','执行时重新加载，预测与训练档案一致；报告仅呈现已归档结果，不重新调用模型。']])])
        if o.get('comparison'):
            c=o['comparison'];content.extend([heading('数据集真实标签（独立对照）',3),p(c['label']),table(c['heads'],c['rows']),p(c['text']),p(c['tip'],'notice')])
        content.append(figures([x for x in items if x['name'].startswith('model_')]))
    else:content.append(p('未取得可校验的模型结果。','notice'))
    content.append(heading('五、文献依据'))
    if rs=='verified':
        content.append(p('RAG 查询：'+ref['output']['query']))
        retrieval=ref['output'].get('retrieval')
        if retrieval and retrieval.get('route'):
            route=retrieval['route']
            content.append(p('自动检索 · '+route['label']+' ｜ '+route['reason']))
        if retrieval:content.append(p('检索策略：'+retrieval['method']+'；语料 SHA-256：'+retrieval['library_sha256']))
        refs(content,ref['output']['hits'],ref['evidence_id'])
    elif ms=='verified':
        content.append(p('未单独执行 RAG；以下为模型接口自带参考片段。'));refs(content,mod['output'].get('hits',[]),mod['evidence_id'])
    else:content.append(p('未取得可校验的文献结果。'))
    content.append(heading('六、结论边界与复核建议'))
    if src['kind']=='bearing':
        content.append(p('核对转速、轴承型号、滚动体几何参数、负载、采集条件，比较同工况健康基线和独立设备。正常 CWRU 原始 48 kHz 重采样至 12 kHz，故障记录原始 12 kHz；采集差异可能影响分类。单条公开记录的窗口分类不能证明现场泛化能力。','notice'))
    else:content.append(p('核对负载切换、传感器漂移、测量通道单位及维护记录。原始柴油机时间戳不等间隔，时域统计按采样点计算而非时间加权，不能直接做 FFT；模型输出只描述异常与否，无法定位故障部件。','notice'))
    content.append(p('本报告为自动整理的本地真实计算与文献摘录；无额外大模型推理。原文相关性不能证明模型预测正确。'))
    content.append(heading('附录：可复现实验参数'))
    man=r['manifest'];content.append(table(['项目','记录'],[['数据文件',man['source']['path']],['ZIP 成员',man['source'].get('zip_member')],['数据 SHA-256',man['source']['sha256']],['训练数据清单 SHA-256',man.get('training_manifest')],['环境',' / '.join(f'{k} {v}' for k,v in man['versions'].items())]]))
    for s in r['steps']:
        content.extend([heading(s['evidence_id']+' · '+TOOLS[s['tool']],3),pre(s.get('input',{})),p('完整结果 SHA-256：'+str(s.get('result_sha256','—')),'hash'),p('归档摘要 SHA-256：'+str(s.get('summary_sha256','—')),'hash')])
    content.append('<details open><summary>代码与本地文献清单 SHA-256</summary>'+table(['代码文件','SHA-256'],man.get('code',{}).items())+table(['本地文献文件','SHA-256'],man.get('library_docs',{}).items())+'</details>')
    adaptive_section(r,content)
    return doc(device+'故障诊断实验报告',src['id']+' · '+r['created'],content)

def adaptive_section(r,content):
    from adaptive_lab import policy
    from workflow_lab import router as w
    a=r.get('adaptive')
    if not a:return
    content.append(heading('自主 Agent 决策与证据复核'))
    status={'complete':'证据采集完成','needs_review':'需要人工复核','ready':'未完成','running':'执行中','interrupted':'执行中断'}
    content.append(p('策略 '+a['version']+'；状态：'+status.get(a['status'],a['status'])+'；工具预算 '+str(a['max_actions'])+' 次；DeepSeek 尝试 '+str(a['remote_attempts'])+' 次。'))
    if a.get('memory'):
        m=a['memory']
        content.append(p('历史步骤来源 '+m['id']+'。参考顺序为 '+' → '.join(policy.NAMES[k] for k in m['order'])+'。本次证据由当前任务重新计算。'))
    if a.get('recovery'):
        recovery=a['recovery']
        content.append(p('服务中断后仅本地恢复：'+recovery['time']+'；保留证据 '+(', '.join(recovery['preserved']) or '无')+'；中断动作 '+(', '.join(recovery['interrupted']) or '无')+'。','notice'))
    all_steps={s['evidence_id']:s for s in r['steps']+a['extras']}
    content.append(table(['动作','证据','决策方式','选择依据','结果'],[[policy.NAMES.get(d['action'],d['action']),d['evidence_id'],d['source']+(' · '+d['call_id'] if d.get('call_id') else ''),d['reason']+('；'+d['remote_note'] if d.get('remote_note') else ''),'摘要校验一致' if policy.verified(all_steps.get(d['evidence_id'],{}),w.digest) else '未取得可校验结果'] for d in a['decisions']]))
    for s in a['extras']:
        content.append(heading(s['evidence_id']+' · '+policy.NAMES.get(s.get('action'),s['tool']),3))
        if not policy.verified(s,w.digest):
            content.append(p('补充证据摘要未通过校验或动作未完成。','notice'));continue
        o=s['output'];content.append(pre(s.get('input',{})))
        if s['tool']=='signal':
            content.append(p('补充区段：起点 '+str(o.get('start'))+'；点数 '+str(o.get('count'))+'；'+('非等间隔趋势' if o.get('timed') else '等间隔分析')))
            content.append(table(['统计特征','值'],o.get('stats',[])))
        elif s['tool']=='refs':
            content.append(p('改写检索词：'+o.get('query','')));refs(content,o.get('hits',[]),s['evidence_id'])
        content.append(p('摘要 SHA-256：'+s['summary_sha256'],'hash'))
    # Reassess against verified stored evidence. Never claim an incomplete run was finished.
    if a.get('final') and a['status'] in ('complete','needs_review'):
        actual=policy.conclusion(r,policy.inspect(r,w.digest))
        content.append(p(actual['message'],'notice'))
        for issue in actual['issues']:content.append(p('待复核：'+issue,'notice'))
        for note in actual['limitations']:content.append(p(note))
    else:content.append(p('本次自主执行没有完成最终检查，请勿将中间结果视为最终诊断。','notice'))
    content.append(p('补充证据与主图表分开归档；复核规则为演示性启发式，不代表已校准的诊断概率。'))

def comparison_report(rows,groups,items):
    content=[heading('一、所选实验'),p('每条记录均独立报告，公开标签不等于模型预测。没有可核验摘要的步骤不纳入指标比较。','notice')]
    content.append(table(['记录','任务','时间 / 公开标签','信号 / 模型 / 文献'],[[r['source']['id'],r['question'],r['created']+' · '+r['source']['label'],' / '.join(STATE.get(r[k],r[k]) for k in ('signal_state','model_state','refs_state'))] for r in rows]))
    content.append(heading('二、同通道信号对比'))
    if not groups:content.append(p('没有至少两条通道、单位、采样率、片段设置与分析参数相容的记录，不绘制跨组对比图。','notice'))
    for i,g in enumerate(groups,1):
        s=g[0]['signal']
        content.append(heading('组 '+str(i)+' · '+s['channel']+' ('+s['unit']+')',3))
        content.append(p('片段起点 '+str(s['start'])+'，'+str(s['count'])+' 点；采样率 '+fmt(s['fs'])+' Hz；窗长 '+str(s['window'])+'；'+('不等间隔；统计不按时间加权' if s['timed'] else '等间隔')))
        content.append(table(['记录','均值','RMS','标准差','峭度','峰值因子','峰峰值'],[[r['source']['id']]+[r['signal'][k] for k in ('mean','rms','std','kurtosis','crest','peak_to_peak')] for r in g]))
    content.append(p('正常 CWRU 原始 48 kHz 重采样至 12 kHz，故障记录原始 12 kHz。即使参数相容，采集条件、负载与严重度仍可能不同；不据此给出故障阈值。','notice'))
    content.append(figures([x for x in items if x['name'].startswith('signal-')]))
    content.append(heading('三、模型与公开标签对照'))
    b=[];d=[]
    for r in rows:
        m=r['model']
        if not m:continue
        ref=m['artifact']['id'][:8] if m.get('artifact') else '原有基线'
        for a in m['accuracy'] or []:b.append([r['source']['id'],m['label'],m['split'],a['name']+' / '+ref,m.get('window'),a['correct'],a['total'],rate(a['rate'])])
        if m['counts']:
            d.append([r['source']['id'],m['method']+' / '+ref,m['split']]+[m['counts'][k] for k in ('tn','fp','fn','tp')]+[rate(m['recall']),rate(m['fpr'])])
    if b:content.extend([heading('轴承 · 独立记录窗口判对比例',3),table(['记录','标签','留出策略','模型','窗口','正确','总数','比例'],b)])
    if d:content.extend([heading('柴油机 · 独立试验异常检测',3),table(['记录','模型','留出策略','TN','FP','FN','TP','召回率','误报率'],d)])
    if not b and not d:content.append(p('没有可核验的独立标签对照结果。'))
    content.append(figures([x for x in items if x['name'].startswith('model-')]))
    content.append(p('不合并重叠窗口、不同负载、不同试验，也不将同一记录重复运行视为独立设备。不做跨设备排名；无分母的指标显示为—。','notice'))
    content.append(heading('四、实验档案索引'))
    content.append(table(['记录','实验 UUID','检索片段数'],[[r['source']['id'],r['id'],r['ref_count']] for r in rows]))
    return doc('多实验对比报告',str(len(rows))+' 条已归档实验 · 本地生成',content)
