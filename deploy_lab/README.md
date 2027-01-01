# FaultLab V2.0 隔离部署与自检（兼容原 V1.7 卷）

原桌面版继续使用项目根目录的 Start.cmd，地址为 http://127.0.0.1:8766/ 。部署版使用独立的管理员、Cookie 与 SQLite 数据卷，地址为 http://127.0.0.1:8767/account 。以下操作均从 FaultLab 根目录执行。

## 第一步　离线自检

双击 scripts/windows/DockerCheck.cmd。在全新临时目录中组装网页，测试账号、文献检索、数据库重开、模拟信号检测和两份公开样本诊断。测试中的管理员与文献随临时目录清理，不会写入桌面版。无需 Docker 或 DeepSeek 密钥。若未安装 Docker，看到“本地隔离检查已通过”后还会显示环境提示。若已安装，则会另行检查 Compose 配置。

## 第二步　启动本机部署版

1. 安装并启动 Docker Desktop，选择 Linux 容器模式。请确认当前 Docker 上下文为本机。首次构建需要联网下载基础镜像和 Python 依赖。
2. 双击 scripts/windows/DockerStart.cmd。它用独立目录组装软件，校验并只读挂载本地 16 份 CWRU 文件和柴油机数据包。不要移动这些原文件。若校验失败，启动过程会停止。
3. 在终端输入新管理员名和新密码。用户名支持 2–32 位中英文、数字、下划线、短横线，密码为 12–128 位且不能全为空白。输入密码时没有星号或字符，输完按回车，再输入相同密码确认。用户名或密码不符合要求时可直接重试。已有管理员会自动跳过该步骤。
4. 等待健康检查成功，打开 http://127.0.0.1:8767/account 登录。先试“自动诊断”中的 CWRU 106，再试柴油机第 5 份公开记录。资料库初始为空，可导入可公开的测试文本。首次启动后不需要重新创建账号。
5. 从“个人空间”退出后访问 /library 应返回 401。重新启动后确认可用原部署账号登录并查到之前导入的测试资料。

### 创建管理员时中断

如果镜像已经构建好，双击 scripts/windows/DockerResume.cmd。脚本会检查本机 faultlab17-web:latest 镜像并复用 faultlab17_state 数据卷，只在初始化容器中挂载新版输入脚本，跳过下载与构建。已有管理员不会被重置。看到“部署版登录地址”后再按任意键关闭窗口。只有本地缺少镜像时才需要重新运行 scripts/windows/DockerNetworkStart.cmd。

启动成功后会自动检查 8767 端口，也可以双击 scripts/windows/DockerVerify.cmd 重新检查。该检查不提交密码，不跟随重定向，依次验证匿名账号状态、登录页、首页跳转、文献库访问保护与网页初始化限制。它不检查 Docker 数据卷在容器重建后的持久性。

在已经激活 all-in-rag 的终端中查看或停止部署实例。

```powershell
python deploy_lab/manage.py status
python deploy_lab/manage.py stop
```

停止后双击 scripts/windows/DockerStart.cmd 可再启动。停止保留 faultlab17_state 数据卷。不要删除该卷，也不要使用清理卷的命令。部署前应单独备份重要资料。桌面版使用项目 private 目录中的数据库，部署版账号不会出现在桌面版数据库中。

## 第三步　导出到其他机器

在 all-in-rag 环境中执行以下两种导出命令中的一种。目标目录必须是项目以外的新目录。

```powershell
python deploy_lab/manage.py export ../FaultLab-server
python deploy_lab/manage.py export ../FaultLab-server-public --samples
```

第一种适合演示文献导入、模拟信号检测和账号功能。依赖实测样本的诊断需用第二种。第二种额外生成 samples 目录，样本以只读方式挂载，镜像不收录它们。移交样本前请确认对应数据集的使用许可。请只传输完整的导出目录，保留 .dockerignore 和 src/.deployment 等隐藏文件。不要传输原项目目录、个人论文、.env 或桌面版数据库。

在有 Linux 容器引擎和 Docker Compose 的目标机器上进入导出目录，执行以下命令。

```sh
docker compose config --quiet
docker compose build web
docker compose run --rm --no-deps web python container_server.py
docker compose up -d --wait --wait-timeout 120 --no-build
docker compose ps
```

如果启动失败，运行 `docker compose logs --tail 80 web` 查看原因。默认只监听目标机器的回环地址。远程查看时，从自己的电脑建立 SSH 隧道，替换用户名和主机名，保持终端开启。

```sh
ssh -N -L 127.0.0.1:18767:127.0.0.1:8767 username@server
```

打开 http://127.0.0.1:18767/account 。无需对公网开放 8767。访问不同部署实例时可用不同浏览器配置文件隔离会话。

## 数据边界与验收范围

- 镜像只复制 sources.txt 指定的源码、examples.sha256 校验的 8 份基准资料和部署入口。基准资料包含预计算结果、原参考文献的题录和摘要校验值。桌面版论文正文、数据库、已有对话、模型、报告、原始数据、密钥和已生成网页均不随镜像传输。
- 默认禁用外部模型，部署版的 DeepSeek 问答和在线工具调用不可用。原桌面版的模型配置不变。原始论文评估集也未迁移，依赖其内容和页码的基准评估无法原样复现。
- 空库和单段文本在部署时进行检索适配，桌面版已经通过评估的混合检索器代码不变。模拟信号测试和公开样本诊断用于验证流程，不能据此证明模型的泛化性能。
- 自检通过不能代替 Linux 容器验收。还需在 Docker 上验证镜像构建、数据卷读写和重启持久性。此配置用于个人演示，未配置公网域名、HTTPS、反向代理或公网访问控制。

## Docker Hub 连接超时

如果出现 auth.docker.io 超时，先确认 Windows 系统代理可用。在 Docker Desktop 的 Settings → Resources → Proxies 中将 Docker Desktop proxy 设为 System proxy，Containers proxy 设为 Same as host proxy 或 System proxy。应用设置后双击 scripts/windows/DockerNetworkStart.cmd。该脚本检查 Windows 到认证端点和镜像仓库的连接，仅显示路径和状态码，然后检查本地 python:3.12-slim 的仓库摘要，缺失时使用 Docker 引擎从 Docker Hub 拉取。成功后继续执行正常启动流程。脚本不修改代理、DNS 或证书设置。匿名访问仓库 /v2/ 返回 401 是预期的认证挑战。即使 Windows 测试成功，是否能拉取镜像仍取决于 Docker 的实际结果。

构建命令和 Docker Desktop 的网络路径可能不同。两个启动脚本都会保留终端已有的 HTTPS_PROXY、ALL_PROXY 和 NO_PROXY 设置。若未指定 HTTPS_PROXY 或 ALL_PROXY，脚本会查询当前 Windows 用户对 auth.docker.io 使用的系统代理，只接受不含凭据的本机 HTTP 或 HTTPS 代理地址。只将地址传给该次 Docker 命令，不写注册表、Dockerfile、容器环境或全局设置。跳过重复拉取不保证构建全程离线，构建器仍可能校验镜像元数据，安装 Python 依赖也需要网络。
