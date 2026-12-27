"""Map public test selections to the existing held-out inference pipelines."""
import numpy as np
from .models import LABELS,records,marine

def pick(key):
    if key.startswith('cwru-'):
        for code,(signal,h,_,_,_) in records().items():
            if key==f'cwru-{code}':
                return 'bearing',signal,f'CWRU · {code}.mat · {h} HP · 12 kHz'
    if key.startswith('marine-'):
        for i,(name,file,signal,_) in enumerate(marine()):
            if key==f'marine-{i}':
                return 'diesel',signal,'MU323DGSC · '+file
    raise ValueError('未找到所选记录，请刷新页面重试。')

def compare_bearing(key,hold,rf,cnn):
    code=int(key.split('-')[1])
    _,hp,y,*_=records()[code]
    if hold!=hp:raise ValueError('测试负载未正确留出，已停止对照。')
    hits=[int((v==y).sum()) for v in (rf,cnn)]
    label=LABELS[y]+('' if not y else '故障')
    return dict(label=label,source='CWRU · 驱动端轴承数据',heads=['模型','分类正确的窗口','总窗口'],
        rows=[['随机森林',hits[0],len(rf)],['轻量 CNN',hits[1],len(cnn)]],
        text=f'已知标签为{label}。随机森林判对 {hits[0]}/{len(rf)} 窗，轻量 CNN 判对 {hits[1]}/{len(cnn)} 窗。',
        tip=f'测试使用 {hp} HP。训练仅用其他三种负载的 12 份记录。同一条记录的多个窗口不能算作多台设备。')

def compare_diesel(key,hold,pred):
    i=int(key.split('-')[1])
    if hold!=i:raise ValueError('测试记录未正确留出，已停止对照。')
    label,_,_,truth=marine()[i]
    tn,fp,fn,tp=[int(v) for v in np.bincount(2*truth+pred,minlength=4)]
    rec=f'{tp/(tp+fn):.1%}' if tp+fn else '无异常样本'
    fpr=f'{fp/(fp+tn):.1%}' if fp+tn else '无正常样本'
    return dict(label=label,source='Marine Engine Fault · MU323DGSC',heads=['数据集标签','预测正常','预测异常'],
        rows=[['正常',tn,fp],['异常',fn,tp]],
        text=f'本次试验异常召回率 {rec}，正常误报率 {fpr}。误报 {fp} 点，漏报 {fn} 点。',
        tip='用其他 14 份试验训练。故障名称来自试验记录，模型只判断正常或异常。误报指把正常点判成异常，漏报指把异常点判成正常。')
