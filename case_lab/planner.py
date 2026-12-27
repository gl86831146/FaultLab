"""Local server-side bounded planner. Never calls a model or executes generated code."""
import re
ORDER=('signal','model','refs')
NAMES={'signal':'信号处理','model':'诊断模型','refs':'文献检索'}
VERSION='case-rules-v1'
def choose(q,mode,kind,has_history,available):
    q=q.lower()
    if mode=='review':
        tools=[k for k in ORDER if k in available]
        if not tools:raise ValueError('尚无可以核验的历史证据。')
        return tools,False,['仅回顾已归档证据，不执行新工具。'],True
    if mode not in ('auto','all',*ORDER):raise ValueError('未知工具选择模式。')
    signal=bool(re.search(r'fft|vmd|stft|hilbert|bpfo|bpfi|rms|频谱|包络|时频|振动|波形|信号|峭度|趋势|特征频率|分解|均方根',q))
    model=bool(re.search(r'分类|诊断|模型|随机森林|svm|cnn|异常检测|判断故障|识别故障',q))
    refs=bool(re.search(r'文献|论文|检索|参考资料|综述|依据|rag|解释|为什么|复核|验证|局限|机理',q))
    if mode=='all':wanted=list(ORDER)
    elif mode in ORDER:wanted=[mode]
    elif re.search(r'(仅|只)(做|进行|运行|分析|查找|检索|看)?(文献|论文|检索)',q):wanted=['refs']
    elif re.search(r'(仅|只)(做|进行|运行|分析|看)?(信号|频谱|包络|波形|vmd|stft|fft)',q):wanted=['signal']
    elif re.search(r'(仅|只)(做|进行|运行|看)?(模型|分类|诊断)',q):wanted=['model']
    elif re.search(r'综合|完整|全面|排查',q):wanted=list(ORDER)
    elif has_history and re.search(r'上次|上一轮|前面|继续|结合|这次|之前|复核|验证|为什么|局限',q):
        # Revisit verified related tools; reretrieve for a new question.
        wanted=[k for k in ORDER if (k=='signal' and (signal or k in available)) or (k=='model' and (model or k in available)) or k=='refs']
    elif signal or model or refs:wanted=[k for k,v in zip(ORDER,(signal,model,refs)) if v]
    else:wanted=list(ORDER)
    if mode=='auto':
        for k,pattern in [('signal','信号|频谱|包络|fft|vmd|stft'),('model','模型|分类'),('refs','文献|论文|检索')]:
            if re.search(r'(不要|无需|不需要|不做|不用)(再|进行|运行|分析|查找|检索)?(?:'+pattern+r')',q):wanted=[t for t in wanted if t!=k]
    if not wanted:raise ValueError('当前任务排除了全部支持的工具，请调整任务或手动选择工具。')
    vmd='signal' in wanted and kind=='bearing' and bool(re.search(r'vmd|变分模态|模态分解',q)) and not bool(re.search(r'(不要|无需|不做|不需要)(再|运行|进行)?vmd',q))
    notes=[]
    if kind=='diesel' and 'signal' in wanted:notes.append('柴油机记录是非等间隔过程数据，仅按真实时间戳分析，不运行 FFT、包络谱或 VMD。')
    if kind=='bearing' and 'signal' in wanted and re.search(r'bpfo|bpfi|特征频率',q):notes.append('理论特征频率需真实转速与几何参数，不自动假设。')
    return wanted,vmd,notes,False
