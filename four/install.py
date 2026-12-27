import sys, json, shutil, tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
if not (root/'lab_ui/extra.js').exists() or not (root/'cwru_lab/data').is_dir():
    raise SystemExit('请将整个 four 文件夹放到第一版 FaultLab 目录，与 Start.cmd 并列。')
sys.path.insert(0,str(root))
from fourclass import run
folds=run(root/'cwru_lab/data')
panel=(here/'panel.js').read_text('utf8').replace('FOUR_DATA',json.dumps(folds))
marker='// CWRU4 BEGIN'
end='// CWRU4 END'
def patch(s,anchor):
    if marker in s:
        a=s.index(marker); b=s.index(end,a)+len(end)
        return s[:a]+marker+'\n'+panel+'\n'+s[b:]
    a="el('p','','CWRU 12 kHz 驱动端编号映射"
    b="el('p','',r.labels.length===4?'正常驱动端按 48 kHz 降至 12 kHz，故障驱动端 12 kHz。随机森林 120 棵树，种子 42，窗长 2048 点，无重叠。每类每负载仅一份记录，不能外推到现场。':'CWRU 12 kHz 驱动端编号映射"
    if s.count(a)!=1 or s.count(anchor)!=1:raise ValueError('界面版本不匹配，未写入')
    return s.replace(a,b).replace(anchor,marker+'\n'+panel+'\n'+end+'\n'+anchor)
files={p:patch((root/p).read_text('utf-8-sig'),'function initBenchmark()') for p in ['lab_ui/extra.js','index.html']}
backup=Path(tempfile.mkdtemp(prefix='backup-four-',dir=root/'private'))
for name in files:shutil.copy2(root/name,backup/Path(name).name)
changed=[]
try:
    for name,s in files.items():
        path=root/name
        tmp=path.with_suffix(path.suffix+'.four-new')
        with tmp.open('x',encoding='utf8') as f:f.write(s)
        tmp.replace(path)
        changed.append(name)
except BaseException:
    for name in changed:shutil.copy2(backup/Path(name).name,root/name)
    raise
print('四分类已完成，请刷新原平台的分类实验页。备份目录',backup)
