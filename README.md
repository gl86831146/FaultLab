# FaultLab · 机械故障诊断科研智能体

面向滚动轴承与柴油机故障检测的本地 Web 科研平台（V2.0）。基于 Python、FastAPI、传统机器学习、信号处理与 RAG，探索从数据到诊断及可追溯科研报告的流程。

> 研究原型，不用于未经验证的工业实时决策。本仓库是原有 FaultLab V2.0 的便携源码发布版，而非新项目。默认不联网、不包含论文全文、数据原件、用户密钥或科研档案。

## 功能

| 模块 | 实现 |
| --- | --- |
| 科研工作台 / Agent | DeepSeek 可选工具选择、本地多轮执行、任务证据摘要、历史经验及运行评测 |
| 信号处理 | 时域、FFT、包络谱、STFT、可选 VMD |
| 故障检测 / 诊断 | 统计阈值、公开数据基线、模型预测 |
| 模型训练 | CPU 随机森林、线性 SVM、独立组留出评估、模型持久化、跨设备批量对比 |
| RAG | 文献管理、TF-IDF/LSA 与 BM25、检索评估、可选 DeepSeek |
| 账号与权限 | SQLite 账号、管理员工作台与成员的个人文献问答空间 |
| 实验管理 | 项目、报告、模型记录、审计及备份 |

## V2.0 更新

- 多轮工具调用、授权远程决策与本地回退，过程可追溯。
- 历史经验复用工具顺序，每次重新计算；不把旧结论当成新证据。
- Agent 范围、预算及证据完整性评测，支持 JSON 导出。
- 批量训练对比、流式问答、账号隔离及本地 SQLite 持久化。
- 复现步骤与测试边界：[V2.0 验收说明](V2.0.md)。

## 架构

```mermaid
flowchart TD
  A[Browser / HTML CSS JS] --> B[FastAPI / Uvicorn]
  B --> C[Signal analysis]
  B --> D[Machine learning]
  B --> E[Local RAG]
  B --> F[Research Agent and archives]
  E -. optional .-> G[DeepSeek API]
  C --> H[Local datasets]
  D --> H
  E --> I[Local documents and index]
  F --> J[Private experiments / reports]
  B --> K[SQLite accounts and personal document spaces]
```

## 快速开始

Python 3.12（原版验证环境：Windows Python 3.12.7）。

```bash
git clone https://github.com/gl86831146/FaultLab.git
cd FaultLab
python -m venv .venv
# Linux: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python assemble.py
python -m uvicorn app:app --host 127.0.0.1 --port 8766
```

打开 http://127.0.0.1:8766 。也可在激活 Python 环境后使用 Windows 的 Start.cmd。

**干净仓库无需论文即可启动；模拟故障检测及自有 CSV/XLSX 数据处理可直接体验。** 公开数据训练/自动诊断需先准备公开数据，文献检索需导入合法可用的文献。复现旧实验需额外迁移自己的可信档案；不包含私人工作台验收档案；包含固定公开样本与人工文本流程的历史测试摘要。原版的历史统计并不代表新安装的实时统计。

### 数据集

- Case Western Reserve University Bearing Data Center：<https://engineering.case.edu/bearingdatacenter>，16 条轴承记录。
- Marine Engine Fault，Zenodo：<https://doi.org/10.5281/zenodo.19857425>，15 条柴油机台架试验。
- `data_manifest.json` 记录所需的 17 个文件位置与原版 SHA-256。

已有原版数据的用户可执行（Windows 或 Linux）：

```bash
python scripts/import_assets.py --from "原版FaultLab所在目录"
python scripts/import_assets.py
```

也可依照 [数据准备说明](docs/DATA.md) 从数据提供方获得文件并验证。请遵守数据使用条件。本仓库不重新分发数据和论文原件。

### DeepSeek

复制 .env.example 为 .env，自己在本机填写 DEEPSEEK_API_KEY；需要联网生成时设置 FAULTLAB_OFFLINE=0（Docker Compose）或不要设置为 1（原生启动）。Windows 也可运行 ConfigureKey.cmd。不要将密钥提交到 Git。问答可能产生费用。

### 云服务器

推荐 Linux 虚拟机，2 vCPU / 4 GiB RAM 起步，20–30 GB 磁盘。CPU 基线可运行，不强制 GPU。优先使用 SSH 隧道访问，而非直接开放应用端口。见 [部署说明](docs/DEPLOYMENT.md)。

## 测试

```bash
python -m pip install -r requirements-dev.txt
python assemble.py
python scripts/smoke.py
python -m signal_lab.test_core
python -m account_lab.test_accounts
# 以下需要全部公开数据：
python -m training_lab.test_training
python -B check_v20.py
python -B adaptive_lab/benchmark_local.py
```

## 项目结构

```text
app.py / routes.py     Web 服务、RAG 接口
assemble.py            构建 HTML 前端
signal_lab/            信号处理
dataset_lab/           数据管理
training_lab/          模型训练和推理
agent_lab/             自动诊断
workflow_lab/          科研任务与工具
adaptive_lab/          自主 Agent、经验与评测
account_lab/           SQLite 和账号权限
deploy_lab/            隔离 Docker 构建与验收
rag_lab/ / answer_lab/ 检索与回答评估
report_lab/            证据报告
maintenance_lab/       审计、备份及恢复
private/               本地文献、科研数据、模型（Git 忽略）
docs/                  部署、数据及使用说明
```

## 边界与致谢

本项目学习参考 [Datawhale All-in-RAG](https://github.com/datawhalechina/all-in-rag) 的 RAG 学习路径，并针对轴承和柴油机领域自行扩展。仅发布 FaultLab 源码，不镜像整个教程仓库。第三方数据、文献及依赖权利归相应权利人；本项目尚未选定开放源代码许可证，默认以私有仓库维护，后续经权利核查再决定公开许可。模型结果仅适用于具体基准数据与评估划分。

维护账号：[@gl86831146](https://github.com/gl86831146)。
