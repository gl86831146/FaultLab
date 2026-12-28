# 云服务器部署（初阶科研版）

## 规格与网络

推荐 Ubuntu 24.04/22.04 x86_64，2 vCPU、4 GiB RAM、20–30 GiB 磁盘起步。批量训练/大索引可升级 4 vCPU、8 GiB。没有实测云机压力容量指标。

**安全默认：单用户服务，仅绑定 127.0.0.1。不要把 8766 端口直接开放给公网。** X-Local 请求头只是本地 UI 约定，不是身份验证；V2.0 提供管理员与成员文献空间的权限边界，尚无完整多租户计算隔离和资源配额。SSH 入站建议只允许自己的 IP，使用 SSH 密钥。

## 路径 A：Linux 原生 Python（推荐）

1. 申请虚拟机，安装 Git 和 Python 3.12（或对应 Miniconda 环境）。
2. 使用授权方式克隆私有仓库，不能把 GitHub token 写进 URL 或配置文件。
3. 激活 Python 环境，安装 requirements.txt。
4. 将数据文件安全传到 data_manifest.json 指定位置；运行 python scripts/import_assets.py 验证。
5. python assemble.py，随后运行 python -m uvicorn app:app --host 127.0.0.1 --port 8766 --workers 1。
6. 本机另开终端：ssh -N -L 8767:127.0.0.1:8766 USER@SERVER_IP 。浏览器打开 http://127.0.0.1:8767 。
7. 长期运行可由 systemd 托管（非 root 单用户；WorkingDirectory 指向仓库；ExecStart 指向虚拟环境 python 并使用上述 Uvicorn 参数；Restart=on-failure）。访问和运行用户须有 private/ 写权限。

## 路径 B：Docker Compose

先在服务器安好 Docker Engine 和 Compose 插件，进入仓库：

```bash
mkdir -p private cwru_lab/data four/normal
cp .env.example .env
chmod 600 .env
export FAULTLAB_UID=$(id -u)
export FAULTLAB_GID=$(id -g)
docker compose build
docker compose run --rm --no-deps faultlab python container_server.py
docker compose up -d
docker compose ps
docker compose logs --tail 100
```

默认仅绑定服务器回环地址，采用同样 SSH 隧道。首次启动必须在交互终端创建管理员（密码 12–128 字符），再启动服务。private/ 以挂载方式持久化。根目录 Compose 默认为无原始数据的演示版。需要公开样本时，在已通过数据文件校验的源码目录执行 python deploy_lab/manage.py export ../FaultLab-deploy --samples，按 deploy_lab/README.md 使用隔离构建目录；不要挂载覆盖应用源码。Compose 默认关闭联网生成；要启用，请仅在服务器 .env 配置自己的密钥并设置 FAULTLAB_OFFLINE=0，执行 docker compose up -d。不要把 private/ 传到 GitHub。

## 对外演示与生产上线

若导师、同学需要直接通过公网 URL 访问，先验证可信 HTTPS 反向代理及现有身份认证、访问限制、资源配额、上传审计、任务并发控制和数据隔离。当前不建议匿名公网上线。训练和 PDF 解析均可能消耗资源，DeepSeek 可能产生费用。没有服务器和域名时不要声称已上线。临时体验到期前导出科研数据，停止/删除实例及其收费关联资源；检查云账单和预算提醒。
