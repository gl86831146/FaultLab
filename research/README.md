# FaultLab 轴承模型对比

这是第一版的增量模块。结果离线预计算，展示和保存报告无需安装 PyTorch。尚未替换在线检测算法。训练脚本仅在主动重跑时需要 CPU PyTorch，版本见 results.json，另沿用原项目的依赖。

把 research 目录置于 FaultLab 内。先确认 diesel_lab/train.py、marine.zip、四分类数据和原版 assemble.py 均存在，且没有其他训练正在写文件。运行 python research/integrate.py 会备份现有页面、组装脚本和柴油机结果，检查 15 份试验是否已生成，必要时重跑柴油机训练。启动后用 python research/check_local.py 核验本地页面。node research/smoke.cjs 验证面板交互。python research/compare.py 重新训练后需运行 python assemble.py 更新页面。恢复时使用 private/backup-models- 对应目录中三份备份，把 metrics.json 放回 diesel_lab，其他两份放回根目录。

## 设计与限制

使用项目已保存的 CWRU 数据。正常编号 97–100 按 48 kHz 降至 12 kHz，内圈 105–108、滚动体 118–121、外圈 130–133 为 12 kHz。每个 2048 点窗口无重叠。每次留出一个负载的四个文件，其他三个负载训练。每轮用 42、43、44 三个随机种子，测试幅值系数 1、0.5 和 2 复用同一模型。平均准确率和宏 F1 按负载与种子等权。所有评估反复使用同一组 915 个窗口。

随机森林沿用原版时频特征。两种神经网络采用每窗 16 帧、每帧 16 个频带的对数幅值序列，标准化参数仅来自训练数据。训练 12 轮，无测试集早停。RMS 方案是观察结果后追加的对照，按窗去均值并除以均方根，按定义消除了正比例缩放。结果不能解释为对噪声、漂移或新设备的泛化能力。建议保留原始 RMS 作独立强度指标，避免遗漏仅表现为幅值的异常。实验仅作研究对比。

数据来源 https://engineering.case.edu/bearingdatacenter/download-data-file
