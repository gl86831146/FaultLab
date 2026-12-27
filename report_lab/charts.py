"""Academic charts with explicit axes; never silently substitute replayed results."""
import os,io,threading
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parents[1]/'private/mplconfig'))
import matplotlib
matplotlib.use('Agg')
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
import numpy as np
LOCK=threading.RLock()
TEAL='#087e88';BLUE='#416bb2';GREY='#647985';ORANGE='#c67835'

def fig(rows=1,height=2.9):
    f=Figure(figsize=(7.4,height),layout='constrained',facecolor='white')
    FigureCanvasAgg(f);a=f.subplots(rows,1,squeeze=False).ravel()
    for ax in a:
        ax.grid(True,color='#dce5e8',linewidth=.55)
        ax.set_axisbelow(True)
        ax.spines[['top','right']].set_visible(False)
        ax.tick_params(labelsize=9,direction='out',color='#71828a')
        ax.set_facecolor('white')
    return f,a
def line(name,title,caption,p,xlabel,ylabel):
    f,(ax,)=fig()
    ax.plot(p['x'],p['y'],color=TEAL,linewidth=.85)
    ax.set(xlabel=xlabel,ylabel=ylabel,title=title)
    ax.margins(x=0)
    return name,title,caption,f
def signal_figures(o):
    unit=o['meta']['unit']
    if o['timed']:
        yield line('trend','Time-stamped trend','按真实秒时间戳绘制（展示采样点为极值保留下采样）；非等间隔，不计算频谱。',o['wave'],'Time (s)',f'Value ({unit})')
        return
    yield line('waveform','Time-domain waveform','当前片段时域波形；展示按极值保留下采样。',o['wave'],'Time (s)',f'Amplitude ({unit})')
    yield line('fft','Single-sided FFT amplitude spectrum','去均值、Hann 加窗、相干增益校正单边幅值谱；不是 PSD。',o['fft'],'Frequency (Hz)',f'Amplitude ({unit})')
    yield line('envelope','Hilbert envelope spectrum','Hilbert 包络谱；频率峰值是观测，需结合轴承实际几何参数与转速复核。',o['envelope'],'Frequency (Hz)',f'Amplitude ({unit})')
    s=o['stft'];f,(ax,)=fig(height=3.35)
    z=ax.pcolormesh(s['t_edges'],s['f_edges'],s['db'],shading='flat',cmap='viridis',vmin=-80,vmax=0,rasterized=True)
    ax.grid(False);ax.set(xlabel='Time (s)',ylabel='Frequency (Hz)',title='STFT - relative magnitude')
    f.colorbar(z,ax=ax,label='Relative magnitude (dB)')
    yield 'stft','STFT 时频图','Hann 窗、50% 重叠；相对幅值 -80 至 0 dB，展示聚合为最大值，非定量能量谱。',f
    if o.get('vmd'):
        v=o['vmd'];f,axes=fig(rows=len(v['modes']),height=max(4.0,1.55*len(v['modes'])))
        for i,(ax,m,hz) in enumerate(zip(axes,v['modes'],v['centers'])):
            ax.plot(np.asarray(m['x'])+o['start']/o['fs'],m['y'],color=TEAL,linewidth=.8);ax.margins(x=0)
            ax.set(ylabel=unit,title=f'Mode {i+1}  |  center {hz:.1f} Hz')
        axes[-1].set_xlabel('Time (s)')
        yield 'vmd','VMD 模态','实验性分解（去均值），前 '+str(v['count'])+' 点；'+('已收敛' if v['converged'] else '未收敛，不应当作可靠模态')+'；残差 RMS '+format(v['residual_rms'],'.5g')+' '+unit+'。',f
def model_figures(kind,m):
    artifact=m.get('model_artifact')
    if artifact:
        model='RF' if artifact['config']['algorithm']=='rf' else 'Linear SVM'
        labels=['Normal','Inner race','Ball','Outer race'] if kind=='bearing' else ['Normal','Anomaly']
        if kind=='bearing':
            f,(ax,)=fig(height=3.0);x=np.arange(len(labels))
            ax.bar(x,[r[1] for r in m['rows']],.52,color=TEAL);ax.set_xticks(x,labels)
            ax.set(ylabel='Predicted windows',title=model+' - predictions on held-out record')
            yield 'model_votes','保存模型预测窗口分布','使用训练时的窗口和特征重新加载模型；已核对归档预测，不代表新设备泛化。',f
        v=np.asarray(artifact['record_metrics']['matrix'],dtype=int)
        f,(ax,)=fig(height=3.5);ax.imshow(v,cmap='Blues');ax.grid(False)
        ax.set_xticks(range(len(labels)),labels);ax.set_yticks(range(len(labels)),labels);ax.set(xlabel='Predicted',ylabel='True label',title=model+' - held-out record confusion matrix')
        for i,j in np.ndindex(v.shape):ax.text(j,i,str(v[i,j]),ha='center',va='center',weight='bold',color='white' if v[i,j]>max(1,v.max())*.55 else '#183746')
        yield 'model_saved_confusion','保存模型独立记录混淆矩阵','与训练档案相同的留出记录复核预测；不是训练集成绩，也不是额外独立测试。',f
        return
    if kind=='bearing':
        rows=m['rows'];f,(ax,)=fig(height=3.0);x=np.arange(len(rows))
        # Original label order is fixed by the existing model pipeline.
        ax.bar(x-.17,[r[1] for r in rows],.34,label='RF',color=TEAL);ax.bar(x+.17,[r[2] for r in rows],.34,label='CNN',color=BLUE)
        ax.set_xticks(x,['Normal','Inner race','Ball','Outer race'])
        ax.set(ylabel='Predicted windows',title='Model predictions on selected record');ax.legend(frameon=False)
        yield 'model_votes','模型预测窗口分布','两种模型对本记录的预测窗口数量；不是泛化准确率。',f
    elif m.get('comparison'):
        a,b=m['comparison']['rows'];v=np.array([a[1:],b[1:]],dtype=int)
        f,(ax,)=fig(height=3.4);im=ax.imshow(v,cmap='Blues');ax.grid(False)
        ax.set_xticks([0,1],['Normal','Anomaly']);ax.set_yticks([0,1],['Normal','Anomaly']);ax.set(xlabel='Predicted',ylabel='True label',title='Anomaly detection confusion matrix')
        for i,j in np.ndindex(v.shape):ax.text(j,i,str(v[i,j]),ha='center',va='center',weight='bold',color='white' if v[i,j]>max(1,v.max())*.55 else '#183746')
        yield 'model_confusion','异常检测混淆矩阵','本次留出试验的实际标签与预测；正常误报与异常漏报必须分别检查。',f
def compare_figures(rows,groups):
    for i,g in enumerate(groups,1):
        f,axes=fig(rows=2,height=4.9);labels=[str(j+1)+': '+r['source']['id'] for j,r in enumerate(g)];x=np.arange(len(g));unit=g[0]['signal']['unit']
        for ax,key,label in [(axes[0],'rms',f'RMS ({unit})'),(axes[1],'kurtosis','Pearson kurtosis')]:
            pairs=[(j,r['signal'][key]) for j,r in enumerate(g) if r['signal'][key] is not None]
            if pairs:ax.bar([p[0] for p in pairs],[p[1] for p in pairs],color=TEAL if key=='rms' else BLUE,width=.55)
            ax.set_xticks(x,labels,rotation=12 if len(g)>3 else 0);ax.set_ylabel(label)
        yield f'signal-group-{i}','同通道信号特征对比 '+str(i),'仅比较单位、通道、片段和分析参数兼容的记录；负载、故障严重度及采集条件仍可能不同。',f
    def run_label(r):
        a=r['model'].get('artifact')
        return r['source']['id']+'\n'+(a['id'][:8] if a else 'baseline')
    bearings=[r for r in rows if r['source']['kind']=='bearing' and r['model'] and r['model']['accuracy']]
    windows=sorted({r['model'].get('window') or 2048 for r in bearings})
    for window in windows:
        g=[r for r in bearings if (r['model'].get('window') or 2048)==window]
        if len(g)<2:continue
        f,(ax,)=fig(height=3.6);x=np.arange(len(g));series={'RF':[],'CNN':[],'SVM':[]}
        for i,r in enumerate(g):
            a=r['model'].get('artifact')
            for j,v in enumerate(r['model']['accuracy']):
                label=('RF' if a['config']['algorithm']=='rf' else 'SVM') if a else ('RF' if j==0 else 'CNN')
                if v['rate'] is not None:series[label].append((i,v['rate']))
        used=[(label,pairs) for label,pairs in series.items() if pairs]
        width=.7/len(used)
        for i,(label,pairs) in enumerate(used):
            ax.bar([j+(i-(len(used)-1)/2)*width for j,_ in pairs],[100*v for _,v in pairs],width*.9,color={'RF':TEAL,'CNN':BLUE,'SVM':ORANGE}[label],label=label)
        ax.set_xticks(x,[run_label(r) for r in g],rotation=10 if len(g)>3 else 0);ax.set(ylabel='Rate (%)',ylim=(0,105),title=f'Per-record correct-window fraction (N={window})');ax.legend(frameon=False)
        yield 'model-bearing-'+str(window),'模型记录对比（窗口 '+str(window)+'）','每条独立留出记录分开显示，模型 ID 标注于记录下；不同窗口长度分图，不做合并排名。',f
    g=[r for r in rows if r['source']['kind']=='diesel' and r['model'] and r['model']['counts']]
    if len(g)>=2:
        f,(ax,)=fig(height=3.6)
        for key,color,delta,label in [('recall',TEAL,-.17,'Recall'),('fpr',ORANGE,.17,'False positive rate')]:
            vals=[(j,r['model'][key]) for j,r in enumerate(g) if r['model'][key] is not None]
            ax.bar([j+delta for j,_ in vals],[100*v for _,v in vals],.34,color=color,label=label)
        ax.set_xticks(np.arange(len(g)),[run_label(r) for r in g],rotation=10 if len(g)>3 else 0);ax.set(ylabel='Rate (%)',ylim=(0,105),title='Per-trial anomaly detection metrics');ax.legend(frameon=False)
        yield 'model-diesel','模型记录对比','按独立留出试验分别报告召回率和误报率；无对应类别不绘制，不汇总成一个分数。',f
def render(figures,dpi=180,vector=False):
    out=[]
    with LOCK,matplotlib.rc_context({'font.family':'DejaVu Sans','axes.titlesize':12,'axes.labelsize':10,'svg.fonttype':'none'}):
        for name,title,caption,f in figures:
            try:
                p=io.BytesIO();f.savefig(p,format='png',dpi=dpi,facecolor='white')
                item={'name':name,'title':title,'caption':caption,'png':p.getvalue()}
                if vector:
                    v=io.BytesIO();f.savefig(v,format='svg',dpi=300,facecolor='white');item['svg']=v.getvalue()
                out.append(item)
            finally:f.clear()
    return out
