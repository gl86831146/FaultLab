"""Controlled bilingual graph vocabulary independent of retrieval and evaluation labels.

Only aliases are normalized; this is not open-vocabulary NER or a fact ontology.
Keep existing entity indices stable and distinguish components from fault frequencies.
"""
from rag_lab import retriever as r

TYPES = {
    '设备与部件': '轴承 柴油机 内圈 外圈 滚动体 保持架 喷油器 气缸 驱动端 传感器 实验台',
    '故障与状态': '微弱故障 失火 退化 正常基线',
    '信号与特征': '包络 包络谱 振动 频谱 脉冲 峭度 时频 健康因子 平方预测误差 霍特林 相关性 谱峭度 特征频率 边带 转频 熵 噪声 温度 压力',
    '工况与参数': '转速 负载 采样率 控制限 模态数 惩罚因子 卷积核 全寿命 小样本 类别不平衡',
    '分析与模型': '多元统计 动态增强 变分模态分解 卷积神经网络 极限梯度提升 主成分分析 核密度估计 压缩感知 时频重分配 同步挤压 短时傅里叶变换 小波 希尔伯特 解调 带通滤波 自回归 图像编码 极坐标 对称点阵 密集连接 可变形卷积 注意力 多尺度 池化 随机森林 支持向量机 参数优化 重构 特征提取',
    '任务与评价': '剩余寿命 预测与健康管理 故障诊断 异常检测 状态监测 健康评估 维护决策 寿命预测 单调性 趋势性 消融实验',
    '数据与基准': '凯斯西储 数据集',
}
_TYPES={name:kind for kind,names in TYPES.items() for name in names.split()}
# Keep these graph-only changes independent of the evaluated retrieval vocabulary.
REMOVE={'内圈':{'bpfi'},'外圈':{'bpfo'},'滚动体':{'bsf','ball fault'},'保持架':{'ftf'},
        '随机森林':{'rf'},'采样率':{'khz'},'转速':{'speed'},'负载':{'load'},'控制限':{'threshold'}}
ADD={'内圈':['inner races','inner rings'],'外圈':['outer races','outer rings'],
     '滚动体':['rolling elements'],'喷油器':['injectors','fuel injector','fuel injectors'],
     '气缸':['cylinders'],'卷积神经网络':['convolutional neural networks','cnns'],
     '支持向量机':['support vector machines','svms'],'随机森林':['random forests'],
     '转速':['rotating speed','rotation speed','rotational speed','engine speed'],
     '负载':['engine load','engine loads','motor loads'],
     '包络谱':['envelope spectra'],'频谱':['frequency spectrum','frequency spectra'],
     '振动':['vibration signal','vibration signals','振动信号'],
     '特征提取':['fault feature extraction','signal feature extraction'],
     '希尔伯特':['希尔伯特变换']}
EXTRA="""信号与特征|内圈故障特征频率|bpfi|ball pass frequency inner race|ball passing frequency of the inner race
信号与特征|外圈故障特征频率|bpfo|ball pass frequency outer race|ball passing frequency of the outer race
信号与特征|滚动体自转频率|bsf|ball spin frequency
信号与特征|保持架频率|ftf|fundamental train frequency|cage frequency
故障与状态|内圈故障|inner race fault|inner race faults|inner ring fault|inner ring defects|inner race defect
故障与状态|外圈故障|outer race fault|outer race faults|outer ring fault|outer ring defects|outer race defect
故障与状态|滚动体故障|ball fault|ball faults|rolling element fault|rolling element defects
故障与状态|磨损|wear|abrasive wear
故障与状态|空气滤清器堵塞|air filter blockage|air filter clogging|air filter restriction
故障与状态|喷油故障|fuel injection fault|injection faults|injector fault
设备与部件|燃油系统|fuel system|fuel supply system
设备与部件|涡轮增压器|turbocharger|turbochargers
设备与部件|曲轴|crankshaft|crankshafts
信号与特征|均方根|rms|root mean square|root mean squared
信号与特征|峰值因子|crest factor
信号与特征|标准差|standard deviation
工况与参数|阈值|threshold|thresholds
信号与特征|声发射|acoustic emission|acoustic emissions
信号与特征|缸内压力|cylinder pressure|in cylinder pressure|in cylinder pressures
信号与特征|振动加速度|vibration acceleration|acceleration signal|acceleration signals
分析与模型|快速傅里叶变换|fft|fast fourier transform
分析与模型|梅尔频率倒谱系数|mfcc|mel frequency cepstral coefficient|mel frequency cepstral coefficients
分析与模型|长短期记忆网络|lstm|long short term memory
分析与模型|残差网络|resnet|residual neural network|residual network
分析与模型|自编码器|autoencoder|autoencoders|auto encoder
分析与模型|迁移学习|transfer learning
分析与模型|深度学习|deep learning
分析与模型|机器学习|machine learning
分析与模型|经验模态分解|empirical mode decomposition|emd
分析与模型|非负矩阵分解|non negative matrix factorization|nmf
分析与模型|图注意力网络|graph attention network|graph attention networks
任务与评价|准确率|classification accuracy|diagnostic accuracy|accuracy
任务与评价|召回率|recall rate|recall score
任务与评价|误报率|false alarm rate|false positive rate
任务与评价|混淆矩阵|confusion matrix
数据与基准|训练集|training set|training data
数据与基准|测试集|test set|test data"""

GROUPS=[]
KINDS=[]
for group in r.GROUPS:
    name=group[0]
    GROUPS.append(list(dict.fromkeys([x for x in group if x not in REMOVE.get(name,set())]+ADD.get(name,[]))))
    KINDS.append(_TYPES.get(name,'领域术语'))
for line in EXTRA.splitlines():
    kind,*group=line.split('|')
    assert group[0] not in {x[0] for x in GROUPS}
    GROUPS.append(group)
    KINDS.append(kind)
PATTERNS=[r.pattern(group) for group in GROUPS]

def name(i):return GROUPS[i][0]
def entity_type(i):return KINDS[i]
