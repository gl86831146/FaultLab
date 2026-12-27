# 数据准备

代码版不会上传任何论文文本、密钥、模型或本地科研档案。数据目录从合法来源取得后保存在本机，不纳入 Git。

- 轴承：CWRU Bearing Data Center（https://engineering.case.edu/bearingdatacenter/download-data-file）。正常编号 97–100 放入 four/normal/；故障编号 105–108、118–121、130–133 放入 cwru_lab/data/，保持原始 .mat 文件名。正常数据原始 48 kHz，内部抗混叠降采样至 12 kHz。
- 柴油机：Marine Engine Fault（https://doi.org/10.5281/zenodo.19857425）；原始 ZIP 放入 diesel_lab/marine.zip，不要解压，需与清单哈希完全匹配。数据目录与文件名依据原版来源和指标文件。
- 已有本地原版：python scripts/import_assets.py --from "原版FaultLab目录"。脚本校验 SHA-256 且不会覆盖不同内容。
- 文献：通过文献管理页面上传拥有合法使用权的文本 PDF / UTF-8 文本；知识库与索引保存在 private/。扫描 PDF 无内置 OCR。
- 本地历史：如果确实需要迁移自己的档案，应先备份并通过安全通道传输，使用维护恢复工具或在停止程序后进行受控迁移；不能提交到 GitHub。浏览器问答可单独导出 JSON。

新安装从空知识库开始，第一次导入文献会构建索引。没有实际数据时，公开训练、自动诊断、完整实验复现会不可用；先体验模拟故障检测或自己的 CSV。
