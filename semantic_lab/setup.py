"""Explicit user-run download/setup; all files remain in the project directory."""
import os,shutil,sys,subprocess,urllib.request
from pathlib import Path
from . import models as m
PACKAGES=('onnxruntime==1.24.3','tokenizers==0.22.1','faiss-cpu==1.13.2')
def download(name,filename):
    spec=m.MODELS[name]
    remote,expected,limit=spec['files'][filename]
    dest=m.ASSETS/name/filename
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.is_file() and m.file_hash(dest)==expected:
        print('已校验',name,filename,flush=True);return
    part=dest.with_suffix(dest.suffix+'.part')
    if part.exists() and m.file_hash(part)==expected:
        os.replace(part,dest);return
    start=part.stat().st_size if part.exists() else 0
    if start>=limit:raise ValueError('下载临时文件超出预期：'+str(part))
    url=f"https://huggingface.co/{spec['repo']}/resolve/{spec['revision']}/{remote}"
    headers={'User-Agent':'FaultLab-Semantic-Setup/2.0','Accept-Encoding':'identity'}
    if start:headers['Range']=f'bytes={start}-'
    print('下载',spec['repo'],filename,'从',round(start/1e6,1),'MB 开始',flush=True)
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=60) as res:
        resumed=res.status==206 and res.headers.get('Content-Range','').startswith(f'bytes {start}-')
        if res.status not in (200,206) or res.status==206 and not resumed:raise ValueError('服务器断点响应异常。')
        total=start if resumed else 0
        last=total
        with part.open('ab' if resumed else 'wb') as f:
            while True:
                data=res.read(1024*1024)
                if not data:break
                total+=len(data)
                if total>limit:raise ValueError('远程文件超过预期大小，已停止。')
                f.write(data)
                if total-last>=10_000_000:
                    print(name,filename,round(total/1e6,1),'MB',flush=True);last=total
    if m.file_hash(part)!=expected:
        raise ValueError('模型校验失败。请仅删除此未校验临时文件后重试：'+str(part))
    os.replace(part,dest)
    print('文件 SHA-256 校验通过',filename,flush=True)
def setup():
    m.ASSETS.mkdir(parents=True,exist_ok=True)
    temp=m.ASSETS/'temp';temp.mkdir(exist_ok=True)
    if shutil.disk_usage(m.ASSETS).free<3*1024**3:raise ValueError('项目所在磁盘剩余空间不足 3 GiB，请先腾出空间。')
    env=dict(os.environ,TMP=str(temp),TEMP=str(temp),TMPDIR=str(temp),PIP_CACHE_DIR=str(temp/'pip-cache'),PYTHONUTF8='1')
    from . import core
    if not core.runtime_available():
        print('安装本项目专用运行依赖，不修改原 Conda 环境……',flush=True)
        subprocess.run([sys.executable,'-m','pip','--isolated','--disable-pip-version-check','install','--no-cache-dir','--only-binary=:all:',
            '--index-url','https://pypi.org/simple','--upgrade','--target',str(m.RUNTIME),*PACKAGES],env=env,check=True)
        import importlib;importlib.invalidate_caches()
    for name,spec in m.MODELS.items():
        for f in spec['files']:download(name,f)
    build()
def build():
    from . import core
    print('开始建立本地语义索引，CPU 运算可能需要数分钟或更久。',flush=True)
    def progress(n,total):
        if n%40==0 or n==total:print('向量化',n,'/',total,flush=True)
    result=core.build(progress=progress)
    # Execute real query and reranker, not merely an import check.
    hits=core.search('如何区分轴承内圈与外圈故障','轴承')
    print('索引已建立：',result,'。真实检索命中',len(hits),'个片段。',flush=True)
    if not hits:print('注意：示例未命中，请执行平台的对照评估，不能据此宣称检索提升。',flush=True)
if __name__=='__main__':
    try:
        if '--build-only' in sys.argv:build()
        else:setup()
    except (OSError,ValueError,RuntimeError,ImportError,subprocess.SubprocessError) as e:
        print('本地语义检索准备未完成：',str(e)[:500],flush=True)
        print('原有平台功能不受影响。修复网络或依赖后重新运行。',flush=True)
        sys.exit(1)
