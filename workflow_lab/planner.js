/* Deterministic, inspectable planner. It never executes generated code or sends data. */
function workflowPlan(question,mode,kind){
 const q=question.toLowerCase(),signal=/fft|vmd|stft|hilbert|bpfo|bpfi|频谱|包络|时频|振动|波形|信号|峭度|趋势|特征频率|分解|均方根|rms/.test(q);
 const model=/分类|诊断|模型|随机森林|cnn|lstm|异常检测|判断故障|识别故障/.test(q);
 const refs=/文献|论文|检索|参考资料|综述|依据|rag/.test(q);
 const broad=/综合|完整|全面|复核建议|排查/.test(q);
 const spec=/fft|vmd|stft|hilbert|bpfo|bpfi|频谱|包络|时频|分解|特征频率/.test(q);
 let wanted=[];
 if(mode==='all')wanted=['signal','model','refs'];
 else if(['signal','model','refs'].includes(mode))wanted=[mode];
 else if(/(?:仅|只)(?:做|进行|运行|分析|查找|检索)?(?:文献|论文|检索)/.test(q))wanted=['refs'];
 else if(/(?:仅|只)(?:做|进行|运行|分析)?(?:信号|频谱|包络|波形|vmd|stft|fft)/.test(q))wanted=['signal'];
 else if(/(?:仅|只)(?:做|进行|运行)?(?:模型|分类|诊断)/.test(q))wanted=['model'];
 else if(broad||(!signal&&!model&&!refs)||(/诊断|故障检测/.test(q)&&!signal&&!refs))wanted=['signal','model','refs'];
 else wanted=[...(signal?['signal']:[]),...(model?['model']:[]),...(refs?['refs']:[])];
 if(mode==='auto'){
  if(/(?:不要|不需要|无需|不做)(?:再|进行|运行)?(?:文献|论文|检索)/.test(q))wanted=wanted.filter(x=>x!=='refs');
  if(/(?:不要|不需要|无需|不做)(?:再|进行|运行)?(?:模型|分类)/.test(q))wanted=wanted.filter(x=>x!=='model');
  if(/(?:不要|不需要|无需|不做)(?:再|进行|运行)?(?:信号|频谱|包络)/.test(q))wanted=wanted.filter(x=>x!=='signal');
 }
 const notes=[];
 if(kind==='diesel'&&wanted.includes('signal')&&spec)notes.push('柴油机公开记录为非等间隔过程数据：不执行 FFT、包络谱、STFT 或 VMD，将替换为真实时间戳趋势分析。');
 if(/bpfo|bpfi|特征频率/.test(q)&&kind==='bearing')notes.push('理论故障频率需要真实轴承几何参数和转速；本工作流不会自动假定，需到信号处理工具箱手动计算。');
 if(!wanted.length)notes.push('当前任务排除了所有支持工具。请调整任务或明确选择工具。');
 const vmd=kind==='bearing'&&wanted.includes('signal')&&/vmd|变分模态|模态分解/.test(q)&&!/(不要|无需|不做|不需要)(运行|进行)?vmd/.test(q);
 return {tools:wanted,notes,vmd};
}
if(typeof module!=='undefined')module.exports=workflowPlan;
