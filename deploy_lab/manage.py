"""Build a fresh allowlisted Docker context. No live database or .env is opened."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SECRET = re.compile(rb'(?<![\w-])(?:sk-[A-Za-z0-9_-]{17,}|gh[pousr]_[A-Za-z0-9]{30,})')


def clean_file(name, digest=None):
    source = BASE / name
    if (source.resolve() != source or not source.is_relative_to(BASE)
            or any(part.startswith('.') or part == 'private' for part in source.relative_to(BASE).parts)
            or source.suffix not in (('.json',) if digest else ('.py', '.js', '.css', '.html'))):
        raise ValueError('未授权的源文件 ' + name)
    data = source.read_bytes()
    if SECRET.search(data):
        raise ValueError('疑似包含凭据，已停止打包 ' + name)
    if digest and hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('示例文件已变动，请人工复核 ' + name)
    return data


def stage(folder):
    folder.mkdir(exist_ok=False)
    src = folder / 'src'
    src.mkdir()
    files = {f: None for f in (HERE / 'sources.txt').read_text('utf8').splitlines() if f}
    for line in (HERE / 'examples.sha256').read_text('utf8').splitlines():
        digest, name = line.split()
        files[name] = digest
    for name, digest in files.items():
        data = clean_file(name, digest)
        dest = src / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)

    # The desktop installation pins its evaluated ranker by file digest.
    # Only adapt the empty-corpus path in the deployment copy.
    ranker = src / 'rag_lab/retriever.py'
    code = ranker.read_text('utf8')
    for marker, guard in [
            ('        self.vec=CountVectorizer(', '        if not idx.vocab:return'),
            # Single-chunk BM25 has IDF log(4/3) for every term, even exact matches.
            ('        self.concepts=np.asarray(', '        if n==1:self.bm.data *= 1.5 / math.log(4/3)'),
            ('        q=normalized(q[:500]);idx=self.idx', '        if not self.idx.vocab:return []')]:
        if guard + '\n' + marker in code:
            continue
        if code.count(marker) != 1:
            raise ValueError('检索器已变动，请复核空库处理。')
        code = code.replace(marker, guard + '\n' + marker)
    ranker.write_text(code, encoding='utf8', newline='\n')
    for name in ('compose.yaml', 'Dockerfile'):
        shutil.copyfile(HERE / name, folder / name)
    shutil.copyfile(BASE / 'requirements.txt', folder / 'requirements.txt')
    shutil.copyfile(BASE / 'container_server.py', src / 'container_server.py')
    (src / '.deployment').touch()
    allowed = ['Dockerfile', 'requirements.txt', 'src/container_server.py', 'src/.deployment']
    allowed += ['src/' + name for name in files]
    (folder / '.dockerignore').write_text('**\n' + ''.join('!' + name + '\n' for name in allowed), encoding='utf8')
    print(f'已准备 {len(files)} 个源文件和示例文件，未复制原数据库、原始数据集或 .env。', flush=True)


def samples(folder, testing=False, portable=False):
    """Bind only verified public samples. No mounts of the project or dataset directories."""
    hashes = json.loads((folder/'src/four/hashes.json').read_text('utf8'))
    items = {'diesel_lab/marine.zip':'3fba7aa0c288ae1bc05383fb54bf67cbde209d61b26e3e811d4bc2f22f97442b'}
    for begin in (97,105,118,130):
        for code in range(begin,begin+4):
            name = ('four/normal/' if begin==97 else 'cwru_lab/data/') + str(code) + '.mat'
            items[name] = hashes[str(code)]
    mounts = []
    for name, digest in items.items():
        path = BASE / name
        if path.resolve()!=path or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('公开样本缺失或校验失败 ' + name)
        if testing:
            target = folder / 'src' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path,target)
        source = path.as_posix().replace('$','$$')
        if portable:
            target = folder / 'samples' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            source = './samples/' + name
        mount = {'type':'bind', 'source':source,
                 'target':'/opt/faultlab/'+name,'read_only':True,'bind':{'create_host_path':False}}
        mounts.append('      - '+json.dumps(mount,ensure_ascii=False))
    config = folder/'compose.yaml'
    content = config.read_text('utf8')
    anchor = '      - state:/opt/faultlab/private'
    if content.count(anchor)!=1:
        raise ValueError('请检查 Compose 挂载配置。')
    config.write_text(content.replace(anchor,'\n'.join([anchor,*mounts])), encoding='utf8')
    print('已校验 16 份 CWRU 轴承记录和 1 份柴油机数据包。',flush=True)


def docker_cli():
    # A per-user installation may not yet be on PATH in this Windows session.
    found = shutil.which('docker')
    if found or os.name != 'nt':
        return found
    for location, relative in [('LOCALAPPDATA','Programs/DockerDesktop'), ('ProgramFiles','Docker/Docker')]:
        if os.getenv(location):
            exe = Path(os.environ[location]) / relative / 'resources/bin/docker.exe'
            if exe.is_file():
                return str(exe)
    return None


def docker_ready(check_folder=None):
    docker = docker_cli()
    if not docker:
        print('未找到 Docker 命令。容器未启动，桌面版可继续使用。')
        return False
    for args in (['compose','version'], ['version','--format','{{.Server.Os}}']):
        try:
            p = subprocess.run([docker, *args], capture_output=True, text=True,
                               encoding='utf8', errors='replace', timeout=30)
        except subprocess.TimeoutExpired:
            print('Docker 响应超时。请等待 Docker Desktop 启动完成后重试。')
            return False
        if args[0] == 'compose':
            if p.returncode:
                print('已找到 Docker，但无法运行 Compose 插件。')
                return False
            print(p.stdout.strip(), flush=True)
            if check_folder:
                compose(check_folder, 'config', '--quiet')
                print('Compose 配置检查通过。正在检查引擎。', flush=True)
        elif p.returncode:
            if any(k in p.stderr.lower() for k in ('access is denied','permission denied')):
                print('当前账号无权连接 Docker。请用安装 Docker Desktop 的 Windows 账号运行。')
            else:
                print('未连接到 Docker 引擎。请打开 Docker Desktop，完成首次设置，等待 Engine running 后重试。')
            return False
        elif p.stdout.strip() != 'linux':
            print('当前引擎未处于 Linux 容器模式，请切换后重试。')
            return False
    return True


def compose(folder, *args):
    subprocess.run([docker_cli(),'compose','-p','faultlab17','-f','compose.yaml',*args],
                   cwd=folder,check=True)


def build_error(output):
    """Classify only errors in the base-image step, never a later pip failure."""
    text = output.lower()
    if 'certificate' in text or 'x509:' in text:
        return 'certificate'
    if any(w in text for w in ('unauthorized','403 forbidden','401 unauthorized','denied:','insufficient_scope')):
        return 'access'
    if 'load metadata for' not in text and 'failed to fetch anonymous token' not in text:
        return 'other'
    if 'pip install' in text and ('failed to solve: process' in text or 'no matching distribution' in text):
        return 'other'
    failed = text.rsplit('failed to solve:',1)[-1]
    if not any(w in failed for w in ('auth.docker.io','registry-1.docker.io','docker.io/library/python')):
        return 'other'
    if any(w in failed for w in ('timeout','timed out','failed to respond','connectex:', 'no such host',
                                 'connection reset','network is unreachable','temporary failure in name resolution',
                                 'deadline exceeded', 'connection refused', 'unexpected eof')):
        return 'network'
    return 'other'


def windows_hub_proxy():
    """Ask the current user profile for Docker Hub's route, without reading Docker credentials."""
    if os.name != 'nt':
        return None
    command = r"""
$ErrorActionPreference='Stop'
$proxy=[System.Net.WebRequest]::GetSystemWebProxy()
$uri=[Uri]'https://auth.docker.io/token'
if (-not $proxy.IsBypassed($uri)) {
    $target=$proxy.GetProxy($uri)
    if ($target.IsLoopback -and !$target.UserInfo -and $target.Scheme -in @('http','https')) {
        Write-Output $target.GetLeftPart([System.UriPartial]::Authority)
    }
}
"""
    try:
        p = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                           capture_output=True, timeout=12, text=True, errors='replace')
    except (OSError,subprocess.TimeoutExpired):
        return None
    value = p.stdout.strip()
    match = re.fullmatch(r'https?://(?:127\.0\.0\.1|localhost|\[::1\]):([0-9]{1,5})',value,re.I)
    if p.returncode==0 and match and 1 <= int(match.group(1)) <= 65535:
        return value
    return None


def build_environment():
    # BuildKit's client can obtain the registry token independently of the Docker Desktop engine.
    # Limit this setting to the command process. Never pass it as an image build argument.
    env = os.environ.copy()
    if env.get('HTTPS_PROXY') or env.get('https_proxy') or env.get('ALL_PROXY') or env.get('all_proxy'):
        print('构建命令沿用终端已有的代理设置。',flush=True)
        return env
    proxy = windows_hub_proxy()
    if proxy:
        env['HTTPS_PROXY'] = proxy
        env.setdefault('HTTP_PROXY', proxy)
        print('已将系统代理传给本次 Docker 命令：'+proxy,flush=True)
    else:
        print('未检测到适用于认证请求的本地系统代理，保留原网络设置。',flush=True)
    return env


def cached_python():
    try:
        check = subprocess.run([docker_cli(),'image','inspect','docker.io/library/python:3.12-slim',
                                '--format','{{json .RepoDigests}}'],capture_output=True, text=True,
                               encoding='utf8', errors='replace', timeout=12)
        digests = json.loads(check.stdout) if check.returncode == 0 else None
        return isinstance(digests,list) and any(isinstance(v,str) and re.fullmatch(
            r'(?:(?:docker\.io/)?library/)?python@sha256:[a-f0-9]{64}',v) for v in digests)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return False


def build_once(folder, *options):
    from collections import deque
    command = [docker_cli(),'compose','-p','faultlab17','-f','compose.yaml',
               '--progress','plain','build',*options,'web']
    tail = deque(maxlen=65)
    with subprocess.Popen(command, cwd=folder, env=build_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding='utf8', errors='replace') as proc:
        for line in proc.stdout:
            print(line,end='',flush=True)
            tail.append(line[-2048:])
        code = proc.wait()
    return code, build_error(''.join(tail)) if code else None


def build_web(folder):
    print('正在构建 FaultLab，基础镜像来自 Docker Hub。',flush=True)
    status, reason = build_once(folder)
    if status:
        hints = {
            'network':'Docker Hub 请求超时或无法连接。请保留上方的代理检测、镜像检查和最后一条 ERROR 信息。',
            'certificate':'镜像或依赖下载时证书校验失败。请检查系统时间和受信任证书，不要关闭校验。',
            'access':'服务器拒绝访问。请检查镜像仓库的访问权限或网络策略。',
            'other':'构建未完成，请查看上方最后一条 ERROR。'
        }
        raise SystemExit(hints[reason])


def test(folder):
    src = folder / 'src'
    env = dict(os.environ, FAULTLAB_OFFLINE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    for k in ('DEEPSEEK_API_KEY','PYTHONPATH','PYTHONHOME'):
        env.pop(k, None)
    def run(*args):
        subprocess.run([sys.executable, *args], env=env, cwd=src, check=True, timeout=120)
    run('assemble.py')
    shutil.copyfile(BASE / 'account_lab/test_accounts.py',src / 'account_lab/test_accounts.py')
    run('-m', 'account_lab.test_accounts')
    run('-c', (HERE / 'smoke.py').read_text('utf8'))
    run('-c', (HERE / 'smoke.py').read_text('utf8'), 'reopen')


def verify_http(port=8767):
    """Probe the deployed HTTP boundary without a password, cookies or redirects."""
    from http.client import HTTPConnection

    def request(path, expected):
        conn = HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            conn.request('GET', path)
            response = conn.getresponse()
            if response.status != expected:
                raise ValueError(f'{path} 预期 HTTP {expected}，实际 {response.status}。请检查部署状态。')
            if path == '/' and response.getheader('Location') != '/account':
                raise ValueError('首页未跳转到个人空间。')
            return response.read(131072) if expected == 200 else b''
        except OSError as exc:
            raise ValueError(f'未连通本机 {port} 端口，请检查 scripts/windows/DockerStart.cmd 的启动结果。') from exc
        finally:
            conn.close()

    if json.loads(request('/account/status', 200)) != {'enabled': True, 'user': None}:
        raise ValueError('匿名会话或账号保护状态异常。')
    if b'FaultLab' not in request('/account', 200):
        raise ValueError('未识别到 FaultLab 登录页面。')
    request('/', 303)
    request('/library', 401)
    request('/account/setup', 403)
    print('通过 · 登录页、账号保护、首页跳转、未登录访问拦截和网页初始化限制。')
    print(f'部署版登录地址 http://127.0.0.1:{port}/account')


def proxy_probe():
    """Only print status codes and effective route. Do not print URLs, headers or tokens."""
    if os.name != 'nt':
        return 'unknown'
    command = r"""
$ErrorActionPreference='Stop'
$proxy=[System.Net.WebRequest]::GetSystemWebProxy()
$targets=@('https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/python:pull','https://registry-1.docker.io/v2/')
foreach ($target in $targets) {
  $u=[Uri]$target
  $route='unknown'
  $res=$null
  try {
    $request=[System.Net.HttpWebRequest]::Create($u)
    $request.Proxy=$proxy
    $request.Timeout=7500
    $request.AllowAutoRedirect=$false
    $route=if($proxy.IsBypassed($u)){'direct'}else{'proxy'}
    $res=$request.GetResponse()
    $code=[int]$res.StatusCode
  } catch [System.Net.WebException] {
    $res=$_.Exception.Response
    $code=if($null -eq $res){[string]$_.Exception.Status}else{[int]$res.StatusCode}
  } catch { $code='error' }
  finally { if ($null -ne $res) { $res.Close() } }
  Write-Output "$($u.Host) $route $code"
}
"""
    try:
        result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                                capture_output=True,timeout=25, text=True, errors='replace')
    except (OSError,subprocess.TimeoutExpired):
        return 'unknown'
    records = {}
    for line in result.stdout.splitlines():
        match = re.fullmatch(r'(auth\.docker\.io|registry-1\.docker\.io) (direct|proxy|unknown) (\w+)',line.strip())
        if not match:
            continue
        host,route,code = match.groups()
        records[host]=(route,code)
        print(host, {'direct':'直连','proxy':'走系统代理','unknown':'路径未知'}[route],code,flush=True)
    if len(records)!=2:
        return 'unknown'
    if any(route=='direct' for route,code in records.values()):
        return 'direct'
    if records['auth.docker.io'][1]=='200' and records['registry-1.docker.io'][1]=='401':
        return 'reachable'
    return 'unknown'


def check_hub():
    print('1/2 · 检查 Windows 系统代理。认证端点预期 200，仓库匿名访问预期 401。',flush=True)
    route = proxy_probe()
    print('2/2 · 检查本地 Python 镜像，缺失时由 Docker 拉取。',flush=True)
    if not docker_ready():
        raise SystemExit(1)
    if cached_python():
        print('已找到本地带 Docker Hub 仓库摘要的 Python 3.12-slim，跳过重复拉取。',flush=True)
        return
    result = subprocess.run([docker_cli(),'pull','docker.io/library/python:3.12-slim'], env=build_environment())
    if result.returncode:
        if route=='direct':
            print('Windows 对部分 Docker Hub 域名使用直连。请检查系统代理的例外列表或 PAC 规则。')
        elif route=='reachable':
            print('Windows 可以通过代理连接两个端点。请核对 Docker 的 Containers proxy 和实际拉取错误。')
        else:
            print('Windows 代理测试未确认两个端点均可达。请检查系统代理服务及代理配置。')
        raise SystemExit('官方镜像尚未拉取成功，未启动容器。')
    print('官方镜像已拉取，继续启动 FaultLab。',flush=True)


def resume_setup(folder):
    """Reuse the built image and named volume. Only the setup container sees the new prompt."""
    check = subprocess.run([docker_cli(), 'image', 'inspect', 'faultlab17-web:latest',
                            '--format', '{{.Id}}'],capture_output=True, timeout=20)
    if check.returncode:
        raise SystemExit('无法找到本机 faultlab17-web 镜像，请确认 Docker Desktop 正在运行，或用 scripts/windows/DockerNetworkStart.cmd 完成首次构建。')
    init_config = {'services':{'web':{'image':'faultlab17-web:latest', 'volumes':[
        {'type':'bind','source':(HERE/'container_server.py').as_posix().replace('$','$$'),
         'target':'/opt/faultlab/container_server.py','read_only':True,'bind':{'create_host_path':False}}
    ]}}}
    (folder/'init.yaml').write_text(json.dumps(init_config,ensure_ascii=False),encoding='utf8')
    print('已找到 FaultLab 镜像，复用原数据卷，跳过下载与构建。',flush=True)
    compose(folder,'-f','init.yaml','run','--rm','--no-deps','--pull','never',
            'web','python','container_server.py')


def main():
    if not __debug__:
        raise SystemExit('请关闭 Python 优化模式，保证测试断言生效。')
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','up','stop','status','export','verify','network-start','resume'])
    parser.add_argument('destination',nargs='?',type=Path)
    parser.add_argument('--samples', action='store_true', help='导出时附加已校验的公开样本，独立于镜像')
    args = parser.parse_args()
    if args.action == 'network-start':
        check_hub()
        args.action = 'up'
    if args.action == 'verify':
        verify_http()
        return
    if args.action == 'export':
        if not args.destination:
            parser.error('请指定一个尚不存在的导出目录。')
        dest = args.destination.resolve()
        if dest.is_relative_to(BASE):
            parser.error('请导出到 FaultLab 项目以外的新目录。')
        stage(dest)
        if args.samples:
            samples(dest, portable=True)
        print('部署目录', dest)
        return
    with TemporaryDirectory(prefix='faultlab17-') as tmp:
        folder = Path(tmp) / 'context'
        if args.action == 'check':
            print('所有账号和写入操作仅发生在临时测试目录中。',flush=True)
            stage(folder)
            samples(folder, testing=True)
            test(folder)
            print('本地隔离检查已通过。以下为 Docker 环境检查。',flush=True)
            if not docker_ready(folder):
                raise SystemExit(1)
            print('Linux 容器引擎已就绪。镜像构建和启动需另行执行。')
            return
        if not docker_ready():
            raise SystemExit(1)
        if args.action in ('up','resume'):
            stage(folder)
            samples(folder)
            compose(folder, 'config','--quiet')
            if args.action == 'resume':
                resume_setup(folder)
            else:
                build_web(folder)
                compose(folder, 'run','--rm','--no-deps','--pull','never','web','python','container_server.py')
            compose(folder, 'up','-d','--wait','--wait-timeout','120','--no-build','--pull','never')
            verify_http()
        else:
            folder.mkdir()
            shutil.copyfile(HERE/'compose.yaml', folder/'compose.yaml')
            compose(folder, 'stop' if args.action=='stop' else 'ps')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit('操作已中断。如果镜像已经构建好，可双击 scripts/windows/DockerResume.cmd 继续。') from None
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'步骤未通过，退出码 {exc.returncode}。请查看上方错误。') from None
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc)) from None
