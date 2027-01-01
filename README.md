# FaultLab | 机械故障诊断与文献检索科研智能体

<p align="center">
  <img src="docs/faultlab.svg" width="100%" alt="FaultLab — 轴承与柴油机故障诊断科研平台">
</p>

<h3 align="center">把信号、模型预测和论文原文放进同一份可复核的实验报告</h3>

<p align="center">
  <img alt="FaultLab V2.0" src="https://img.shields.io/badge/FaultLab-V2.0-1e4785?style=flat-square">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3568ab?style=flat-square&amp;logo=python&amp;logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-355678?style=flat-square">
  <img alt="GraphRAG 局部与全局检索" src="https://img.shields.io/badge/GraphRAG-Local%20%2B%20Global-2b62b0?style=flat-square">
  <img alt="CPU 基线" src="https://img.shields.io/badge/Training-CPU-eab249?style=flat-square&amp;labelColor=34465e">
</p>

<p align="center">
  <a href="#screenshots"><b>功能截图</b></a>　·　
  <a href="#quickstart">快速开始</a>　·　
  <a href="#demo">演示流程</a>　·　
  <a href="#architecture">系统架构</a>　·　
  <a href="#evaluation">实测结果</a>　·　
  <a href="docs/DATA.md">数据准备</a>　·　
  <a href="docs/DEPLOYMENT.md">部署指南</a>
</p>

FaultLab 面向滚动轴承和柴油机两类设备。给定一条公开试验记录和一个研究问题，科研 Agent 可以调用信号分析、模型诊断及文献检索工具。每一步保留输入、结果摘要和证据编号，方便从报告回查实验条件和论文页码。

| 信号分析 | 模型实验 | 文献检索 | 科研 Agent |
| :--- | :--- | :--- | :--- |
| 查看波形、频谱与包络谱 | 按工况或试验组留出验证 | 从问题追溯到 PDF 原文 | 记录工具选择、执行与复核 |
| FFT · STFT · VMD | SVM · 随机森林 | BM25 · GraphRAG · E5 | 本地策略 · 可选 DeepSeek |

<a id="screenshots"></a>
## 核心功能实录

**一条轴承振动记录，能给出哪些可核查的诊断依据？** 以下用 CWRU 公开数据演示 Vue 3 工作台。点击截图可查看原图。

| 01 · Agent 如何完成一次诊断 | 02 · GraphRAG 如何追溯出处 |
| :--- | :--- |
| [![本地 Agent 对 CWRU 106 依次执行模型诊断、信号分析和文献检索](docs/screenshots/agent.png)](docs/screenshots/agent.png) | [![局部图谱检索展示一跳与两跳路径，展开后可查看关系原文和页码](docs/screenshots/graphrag.png)](docs/screenshots/graphrag.png) |
| 选中 106 号记录后，Agent 将三次工具调用分别标为 E1、E2、E3。可展开每一步复核结果，或下载报告。 | 搜索内外圈故障的区别，沿「包络谱 → 希尔伯特」返回原文。界面区分规则提取和同句共现，方便人工判断。 |
| **03 · 信号中有哪些周期成分** | **04 · 模型能否识别留出的工况** |
| [![轴承驱动端振动的包络谱、主要峰值和时域统计量](docs/screenshots/signal.png)](docs/screenshots/signal.png) | [![随机森林按负载留出测试，展示四分类混淆矩阵和宏平均 F1](docs/screenshots/training.png)](docs/screenshots/training.png) |
| 取驱动端振动的 4,096 个采样点，查看包络谱峰值、均方根和峭度。可切换到时域波形或时频图交叉核对。 | 将 1 hp 负载组整体留作测试，用其余三组训练随机森林。通过混淆矩阵逐类查看正常、内圈、滚动体和外圈的预测结果。 |

> 截图来自本地实际运行，检索使用自编示例笔记，未调用在线大模型。图中的分类指标仅适用于本次数据划分，不能外推为现场诊断准确率。

<a id="quickstart"></a>
## 快速开始

**首次体验只需 Python 3.12。** 安装依赖后，模拟信号检测和本地文献检索无需 GPU 或 API 密钥。克隆私有仓库需要相应的 GitHub 访问权限。

```bash
git clone https://github.com/gl86831146/FaultLab.git
cd FaultLab
python -m venv .venv
```

在 Windows PowerShell 中运行 `.\.venv\Scripts\Activate.ps1`，在 Linux 或 macOS 中运行 `source .venv/bin/activate`。随后执行以下命令。

```bash
python -m pip install -r requirements.txt
python assemble.py
python -m uvicorn app:app --host 127.0.0.1 --port 8766
```

打开 [本地工作台](http://127.0.0.1:8766/#workbench)，使用期间保留终端窗口。Windows 用户在已激活的环境中也可以运行 `Start.cmd`。

> **从空库开始**　先进入「故障检测」选择模拟轴承信号，再到「文献管理」导入可提取文字的 PDF 或 UTF-8 文本。仓库不包含论文全文、原始数据集、私有对话、模型权重或 API 密钥。

<a id="demo"></a>
## 演示流程

### 复核一次轴承诊断

1. 根据[数据清单](data_manifest.json)准备 CWRU 数据，在「科研工作台」选择轴承诊断示例，核对记录、负载和驱动端通道。
2. 选择本地模式，输入「结合包络谱和模型结果，说明判断内圈故障的依据与局限」，启动研究任务。
3. 展开执行记录，核对信号统计、独立留出预测和文献页码。若没有合适的论文，保留证据不足的提示。
4. 打开科研报告，从证据编号返回原始实验。模型窗口投票比例只描述这条记录上的预测分布。

### 观察 Agent 如何选择检索方法

进入「文献检索」或「智能问答」，在检索方式中选择 **Agent 自动选择**。新建自主研究任务的文献工具已接入相同的本地规则。

| 试着提问 | 首选策略 | 可以核对的证据 |
| :--- | :--- | :--- |
| 如何区分轴承内圈与外圈故障的包络谱？ | 局部搜索 | 具体实体、一至两跳关系和逐条原句 |
| 柴油机故障检测的常用技术有哪些？ | 全局搜索 | 不同研究主题、论文出处与去重页码 |
| 查找柴油机失火相关论文的原文 | 多路融合 | 关键词匹配、召回排名和原始片段 |

如果图谱没有足够的相关证据，系统保留融合结果。可以在「知识图谱」展开「研究主题」查看自动形成的社区。普通文献检索与智能问答保留原有默认策略，语义融合可单独选用。

<a id="architecture"></a>
## 系统架构

```mermaid
flowchart TB
    UI["科研工作台 · 智能问答 · 文献检索"] -->|HTTP| API["FastAPI"]
    API --> A["科研 Agent"]
    API --> R["检索策略选择"]
    A --> S["信号处理"]
    A --> M["模型训练与留出预测"]
    A --> R
    R --> F["多路融合"]
    R --> G["实体路径与社区检索"]
    R -. 手动选择 .-> V["E5 · FAISS · 重排序"]
    F --> P["带页码的论文片段"]
    G --> P
    V --> P
    P -. 授权问答 .-> L["DeepSeek"]
    S --> E["实验档案与科研报告"]
    M --> E
    P --> E
```

- **多路融合**结合 BM25、TF-IDF 与 LSA 的排名以及双语领域词表，按论文和页码去重。
- **图谱检索**区分规则抽取的候选关系与同句共现。加权贪心模块度算法将相关术语分组，全局搜索再从相关社区选取原文。当前采用本地抽取式摘要，未实现大模型社区报告的 Map-Reduce 生成。
- **科研 Agent**按任务范围调用工具，最多执行 5 次。远程工具选择需要另行授权，检索分流本身不消耗模型额度。

<a id="evaluation"></a>
## 实测结果

在同一份本地文献库上测试 **10 篇论文、191 页、1,108 个文本块**。23 道题分为 8 道开发题、12 道留出题和 3 道库外对照。下表仅统计 12 道留出题。

12 道留出题中，多路融合与全局搜索都在 **11 道题** 的前五条结果中找到了标注页。若目标是尽量找全相关页，全局搜索的平均页召回率最高，比多路融合高 **11.11 个百分点**。

| 检索方式 | Hit@5 | MRR@5 | 页召回率@5 |
| :--- | ---: | ---: | ---: |
| 多路融合 | 91.67% | 0.632 | 58.89% |
| 原图谱检索 | 91.67% | 0.628 | 55.83% |
| 增强图谱试验 | 91.67% | 0.628 | 57.50% |
| 局部搜索 | 91.67% | 0.628 | 69.72% |
| 全局搜索 | 91.67% | 0.632 | 70.00% |
| Agent 自动选择 | 91.67% | 0.628 | 69.72% |
| E5 融合与重排序 | 83.33% | 0.542 | 54.72% |

Hit@5 统计前五条中至少出现一个标注页的问题比例。MRR@5 衡量首个正确页的排名。页召回率按题计算已找回的标注页比例，再取平均值。自动检索在 3 道库外对照中均未返回片段。

> 这组题已用于多轮开发验证，题量小且偏向具体问题。结果仅反映当前语料的页级检索表现。回答是否忠实、综述是否完整、模型能否跨设备使用，都需要单独验证。

原始文献由使用者自行准备。运行[检索对照评估](http://127.0.0.1:8766/#rageval)前，请核对[标注来源](rag_lab/gold_sources.json)。[工作流验收记录](adaptive_lab/last_check.json)另行覆盖 12 项任务，使用公开信号、真实基线模型与人工检索样例。

## 数据与可选组件

| 资源 | 用途 | 准备方式 |
| :--- | :--- | :--- |
| [CWRU Bearing Data Center](https://engineering.case.edu/bearingdatacenter) | 16 条轴承记录，按负载留出 | [数据目录与校验](docs/DATA.md) |
| [Marine Engine Fault](https://doi.org/10.5281/zenodo.19857425) | 15 条柴油机台架试验，按试验留出 | 保留原始 ZIP，按清单核验 |
| E5 + FAISS + Cross-Encoder | 可选 CPU 语义检索 | 已导入文献后运行 `python -m semantic_lab.setup`，预留 3 GiB 空间 |
| DeepSeek | 流式回答、可选工具选择 | 将 `.env.example` 复制为 `.env`，在本机填写密钥，按需启用联网 |

已有可信的本地数据目录时，运行 `python scripts/import_assets.py --from "原版FaultLab目录"`，再运行 `python scripts/import_assets.py` 校验。文献库有变动后需重建语义索引。

远程问答会将问题和命中的片段发送给模型服务，可能产生费用。部署前请阅读[安全说明](SECURITY.md)与[部署指南](docs/DEPLOYMENT.md)。

## Windows 工具

根目录保留 `Start.cmd` 和 `StartVue.cmd` 两个启动入口。其他操作在 [scripts/windows](scripts/windows/) 中双击对应脚本，脚本会自动切换到项目根目录。请使用已安装项目依赖的 Python 环境。

| 用途 | 脚本 |
| --- | --- |
| 配置本机密钥、安装可选语义模型 | `ConfigureKey.cmd`、`SetupSemantic.cmd` |
| 重启、恢复可信备份 | `Restart.cmd`、`RestoreBackup.cmd` |
| 使用公开样本检查 Agent | `AgentCheck.cmd` |
| 容器自检、构建、验证 | `DockerCheck.cmd`、`DockerStart.cmd`、`DockerVerify.cmd` |
| 网络重试、恢复已有容器 | `DockerNetworkStart.cmd`、`DockerResume.cmd` |

[离线使用手册](docs/FaultLab-使用手册.html) · [Docker 操作说明](deploy_lab/README.md)

## Vue 工作台预览

经典版继续使用 `Start.cmd`。在项目根目录执行以下命令构建可选的 Vue 3 界面，首次构建后重启本地服务。

```bash
cd web
npm ci
npm run build
cd ..
python start_local.py --vue
```

使用 Node.js 22.14 和 Python 项目环境。Windows 也可在构建后双击 `StartVue.cmd`。预览版与经典版共用 FastAPI、登录权限和本地文献库，无需另开前端服务。

- [工作台](http://127.0.0.1:8766/next/)可预览轴承振动和柴油机排气温度的模拟信号。故障检测入口打开经典版，预览样例不会自动提交。
- [信号处理](http://127.0.0.1:8766/next/#/signal)选择已入库的公开记录，或导入带表头的 CSV、XLSX，填写信号列号和真实等间隔采样率。轴承支持波形、FFT、包络谱、STFT 和可选 VMD。柴油机过程量按原始时间戳绘图。导出的绘图点 CSV 可能已抽稀，请保留原始文件。
- [模型训练](http://127.0.0.1:8766/next/#/training)需要完整的 16 份轴承记录或 15 份柴油机试验。选随机森林或线性 SVM，留出一个负载组或完整试验进行测试。训练结果保存在本机，可复核、导出，或指定一条留出记录带入自主研究。单次训练不能证明现场性能。信号页的上传文件不会用于训练。
- [实验与报告](http://127.0.0.1:8766/next/#/reports)显示最近 50 条工作流记录。选择单条查看复算状态，或选择 2–6 条实验对比，支持下载 HTML 和图表 ZIP。不同设备和工况的指标请分开解读。
- [质量评估](http://127.0.0.1:8766/next/#/quality)可运行本地检索评估、查阅历史结果、准备回答评审题和查看 Agent 证据覆盖情况。评估题库依赖原标注文献。单题生成需要另行授权，可能产生 API 费用。
- [个人空间](http://127.0.0.1:8766/next/#/personal)在已登录的管理员账号下提供独立文献导入、本地检索、授权问答与历史回看。成员仍使用 [账号门户](http://127.0.0.1:8766/account)，权限范围未改变。
- [自主研究](http://127.0.0.1:8766/next/#/agent)选择已入库的公开记录和通道，提出问题后启动独立任务。默认使用本地策略和基线模型。暂停在当前动作结束后生效，恢复时仅在本地继续。可查看决策、复核限制、下载 HTML 报告或导出 JSON 证据。离开页面后，已提交的动作可能继续执行，请从历史任务核对进度。
- [文献检索](http://127.0.0.1:8766/next/#/library)支持自动选择、多路融合、图谱检索、局部与全局搜索、E5 语义重排。图谱路径可展开查看关系出处与页码。语义检索需另备模型和索引。
- [智能问答](http://127.0.0.1:8766/next/#/chat)默认可只查原文。逐次授权后可发送问题和匹配片段给 DeepSeek，可能产生费用。流式草稿等待最终核验，编号通过不代表语义正确。停止接收无法撤销已提交的请求或费用。
- 新版每次独立提问，离开问答页即清空最近 20 条临时记录。经典版的历史记录和报告入口保持可用。
- [全部工具](http://127.0.0.1:8766/next/#/tools)可按名称搜索。23 个入口中，8 个直接进入 Vue 页面，另外 15 个标有「经典版」。勾选「全部用经典版打开」可在本页临时切换。
- 源码在 [web/src](web/src/)。构建产物仅保存在本地。默认 Docker 镜像继续提供经典版。

## 开发与验证

### 修改界面

Vue 界面在 [web/src](web/src/) 中修改。进入 `web` 后运行 `npm run build`，再运行 `npm run check:ui`。浏览器测试使用临时账号和本地服务，Windows 需安装 Edge，Linux 需安装 Chrome。在线问答使用模拟响应。

经典版首页由 [assemble.py](assemble.py) 构建。直接修改根目录的 `index.html` 会在下次构建时被覆盖。

| 要修改的内容 | 源文件 |
| :--- | :--- |
| 页面骨架、基础样式与交互 | [shell.html](frontend/shell.html) · [base.css](frontend/base.css) · [app.js](frontend/app.js) |
| 对话窗口 | [结构](frontend/conversation.html) · [样式](frontend/conversation.css) · [行为](frontend/conversation.js) |
| 各业务面板 | 对应模块目录中的模板、样式与脚本，例如 [semantic_lab](semantic_lab/) |

在仓库根目录执行 `python assemble.py`，刷新页面后检查改动。提交时一并提交生成的 `index.html`，方便直接启动。CI 会从源码重新构建并对照已提交的首页。新增前端依赖文件时，同步更新 [部署文件清单](deploy_lab/sources.txt)。

### 离线检查

```bash
python -m pip install -r requirements-dev.txt
python assemble.py
python scripts/smoke.py
python -m signal_lab.test_core
python -m account_lab.test_accounts
```

<details>
<summary><b>已准备公开数据和匹配的本地文献库？展开完整测试命令</b></summary>

```bash
python -B -m graph_lab.test_graph
python -B -m graph_lab.test_community
python -B -m graph_lab.test_search_modes
python -B -m graph_lab.test_auto
python -B -m training_lab.test_training
python -B adaptive_lab/benchmark_local.py
```

图谱与自动选择测试使用真实本地文献，在线生成环节采用模拟响应。完整复测条件见 [V2.0 验收说明](docs/V2.0.md)。

</details>

## 项目导航

| 目录 | 职责 |
| :--- | :--- |
| [frontend](frontend/) · [ui_shell](ui_shell/) · [theme_lab](theme_lab/) | 基础页面、导航与主题 |
| [adaptive_lab](adaptive_lab/) · [workflow_lab](workflow_lab/) | 工具决策、证据校验、任务档案 |
| [graph_lab](graph_lab/) · [rag_lab](rag_lab/) · [semantic_lab](semantic_lab/) | 图谱与社区、融合检索、向量索引 |
| [signal_lab](signal_lab/) · [training_lab](training_lab/) | 信号分析、训练与独立留出评估 |
| [answer_lab](answer_lab/) · [report_lab](report_lab/) | 流式回答、引用检查与报告导出 |
| [account_lab](account_lab/) · [deploy_lab](deploy_lab/) | SQLite 账号与文献空间、Docker 部署 |

## 致谢与使用边界

项目学习参考 [Datawhale · All-in-RAG](https://github.com/datawhalechina/all-in-rag) 的检索增强生成学习路径。感谢公开数据集的维护者。第三方数据、模型及论文按各自授权使用。本仓库尚未指定开源许可证，研究原型仅用于学习与实验，现场设备决策需另行验证。

维护者 [@gl86831146](https://github.com/gl86831146)　·　[更新记录](CHANGELOG.md)　·　[安全说明](SECURITY.md)
