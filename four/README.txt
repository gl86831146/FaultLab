FaultLab 第一版增量更新 · 轴承四分类
把解压得到的 four 文件夹放在 FaultLab 内，确保 four 与 Start.cmd 同级。双击 four 内的 Install.cmd。它会使用原环境重新训练，备份并修改 lab_ui/extra.js 和 index.html。刷新原平台的分类实验页面。重新运行同一脚本可以复现实验。恢复时把 private/backup-four-对应目录下的 extra.js 和 index.html 分别复制回 lab_ui 和项目根目录。
只影响分类实验展示和报告，故障检测页的在线算法不变。results.json 是打包时的参考结果。hashes.json 为输入文件校验值。
来源 https://engineering.case.edu/bearingdatacenter/download-data-file
https://engineering.case.edu/sites/default/files/编号.mat
正常 97–100，内圈 105–108，滚动体 118–121，外圈 6 点 130–133。每组按 0–3 HP 排列。精确选取对应编号的驱动端通道。正常数据按 48 kHz 处理，依据 4 条记录的转频峰约 29.91、29.56、29.19、28.76 Hz 与台架转速相符，抗混叠降采样至 12 kHz。故障为 12 kHz、0.007 英寸。每次留出一整个负载，余下 12 份记录训练。2048 点无重叠分窗，尾部不完整窗口丢弃。使用原版 12 个特征与随机森林。样本来自单台架，采集差异可能造成偏差，不能外推为实际设备诊断准确率。
