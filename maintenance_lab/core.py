"""FaultLab local backup, checksum validation and create-only recovery.
No secrets, cache files, logs or arbitrary paths; does not deserialize model files.
"""
from pathlib import Path, PurePosixPath
from uuid import UUID,uuid4
from datetime import datetime,timezone
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile
from collections import Counter
import json,os,re,shutil,stat

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'private/safety_backups'
MAX_FILES=3000
MAX_BYTES=2*1024**3
MAX_BACKUPS=20
FOLDERS={'workflow_runs':{'json'},'research_cases':{'json'},'research_projects':{'json'},
         'rag_evaluations':{'json'},'answer_evaluations':{'json'},'training_runs':{'json','csv','joblib'},
         'dataset_records':{'json','csv','xlsx'}}
PUBLIC={'four/normal/'+str(i)+'.mat' for i in range(97,101)}|{'cwru_lab/data/'+str(i)+'.mat' for n in (105,118,130) for i in range(n,n+4)}|{'diesel_lab/marine.zip'}
SINGLE={'private/rag_active.json','acceptance_lab/result.json'}
def now():return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')
def jsonbytes(obj):return json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False).encode('utf8')
def objhash(obj):return sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')).hexdigest()
def uid(s):
    if not isinstance(s,str) or str(UUID(s))!=s:raise ValueError('无效的备份编号')
    return s
def allowed(name):
    if not isinstance(name,str) or '\\' in name or ':' in name or name.startswith('/') or str(PurePosixPath(name))!=name:return False
    if name in SINGLE or name in PUBLIC:return True
    parts=name.split('/')
    if len(parts)==2 and parts[0]=='private' and re.fullmatch(r'doc(?:\d+|_[0-9a-f]{64})\.json',parts[1]):return True
    if len(parts)==3 and parts[0]=='private' and parts[1] in FOLDERS:
        stem,dot,ext=parts[2].rpartition('.')
        try:return bool(dot and ext in FOLDERS[parts[1]] and uid(stem)==stem)
        except (ValueError,TypeError):return False
    return False
def safe(root,name):
    if not allowed(name):raise ValueError('备份文件路径不在允许范围')
    root=root.resolve();p=root.joinpath(*name.split('/'))
    if p.resolve()!=p or not p.resolve().is_relative_to(root):raise ValueError('不允许符号链接或重定向路径')
    return p
def file_hash(f):
    h=sha256();n=0
    while True:
        b=f.read(1024*1024)
        if not b:break
        n+=len(b);h.update(b)
    return h.hexdigest(),n
def hashpath(p):
    with p.open('rb') as f:return file_hash(f)[0]
def candidates(root=ROOT,include_public=False):
    root=root.resolve();paths=set()
    for folder in FOLDERS:paths.update(p.relative_to(root).as_posix() for p in (root/'private'/folder).glob('*') if p.is_file())
    paths.update(p.relative_to(root).as_posix() for p in (root/'private').glob('doc*.json') if p.is_file())
    paths.update(SINGLE)
    if include_public:paths.update(PUBLIC)
    return sorted(x for x in paths if allowed(x) and safe(root,x).is_file())
def category(name):
    if name in PUBLIC:return 'public_data'
    if name.startswith('private/doc'):return 'library'
    if name in SINGLE:return 'configuration'
    return name.split('/')[1]
def backup_path(backup_id,folder=DIR):
    folder=folder.resolve();p=folder/(uid(backup_id)+'.zip')
    if p.resolve()!=p:raise ValueError('备份路径异常')
    return p
def getmanifest(z):
    infos=z.infolist()
    if len(infos)>MAX_FILES+1 or sum(i.file_size for i in infos)>MAX_BYTES+8*1024**2:raise ValueError('备份容量超限')
    names=[i.filename for i in infos]
    if len(names)!=len(set(names)) or 'manifest.json' not in names:raise ValueError('备份清单缺失或重名')
    if z.getinfo('manifest.json').file_size>8*1024**2:raise ValueError('备份清单超限')
    m=json.loads(z.read('manifest.json'))
    if not isinstance(m,dict) or m.get('schema')!=1 or m.get('type')!='FaultLab-local-backup':raise ValueError('不是支持的 FaultLab 备份')
    uid(m['id'])
    if not isinstance(m.get('created'),str) or not isinstance(m.get('public_data'),bool):raise ValueError('Invalid backup metadata')
    rows=m['files']
    if not isinstance(rows,list) or not 0<len(rows)<=MAX_FILES:raise ValueError('备份文件清单无效')
    paths=[]
    for r in rows:
        if not isinstance(r,dict):raise ValueError('Invalid backup entry')
        name=r['path'];paths.append(name)
        if not allowed(name) or not isinstance(r['bytes'],int) or not 0<=r['bytes']<=MAX_BYTES or not re.fullmatch('[0-9a-f]{64}',r['sha256']):raise ValueError('备份清单内容无效')
        i=z.getinfo('files/'+name)
        if i.is_dir() or stat.S_ISLNK(i.external_attr>>16) or i.file_size!=r['bytes']:raise ValueError('备份文件大小或类型不一致')
    if (m['public_data'] and not PUBLIC<=set(paths)) or (not m['public_data'] and PUBLIC.intersection(paths)):raise ValueError('Public data scope mismatch')
    if len(paths)!=len(set(paths)) or set(names)!={'manifest.json'}|{'files/'+p for p in paths} or sum(r['bytes'] for r in rows)>MAX_BYTES:raise ValueError('备份文件集合不一致')
    return m
def verify(path):
    with ZipFile(path) as z:
        m=getmanifest(z)
        for r in m['files']:
            with z.open('files/'+r['path']) as f:h,n=file_hash(f)
            if h!=r['sha256'] or n!=r['bytes']:raise ValueError('备份文件校验失败：'+r['path'])
    return m
def brief(m,p):
    return {'id':m['id'],'created':m['created'],'files':len(m['files']),'bytes':p.stat().st_size,
            'public_data':m['public_data'],'counts':dict(Counter(category(r['path']) for r in m['files']))}
def list_backups(folder=DIR):
    out=[];bad=0
    for p in folder.glob('*.zip'):
        try:
            uid(p.stem)
            if p.resolve()!=p:raise ValueError()
            with ZipFile(p) as z:m=getmanifest(z)
            if m['id']!=p.stem:raise ValueError()
            out.append(brief(m,p))
        except (ValueError,KeyError,TypeError,OSError,BadZipFile):bad+=1
    return sorted(out,key=lambda x:x['created'],reverse=True),bad
def create(root=ROOT,folder=DIR,include_public=False):
    paths=candidates(root,include_public)
    if include_public and not PUBLIC<=set(paths):raise ValueError('公开数据源不完整，无法生成包含公开数据的备份')
    if not paths or len(paths)>MAX_FILES:raise ValueError('备份文件数超限或没有文件')
    if sum(safe(root,n).stat().st_size for n in paths)>MAX_BYTES:raise ValueError('备份超过 2 GiB 上限')
    folder.mkdir(parents=True,exist_ok=True)
    if len(list(folder.glob('*.zip')))>=MAX_BACKUPS:raise ValueError('已到 20 份备份上限，请先将旧备份安全移出备份目录')
    backup_id=str(uuid4());target=backup_path(backup_id,folder);tmp=target.with_suffix('.tmp')
    manifest={'schema':1,'type':'FaultLab-local-backup','id':backup_id,'created':now(),'public_data':include_public,'files':[],
              'note':'本地研究档案备份；不含 .env、浏览器对话、原始 PDF、程序代码或 Python 环境。仅恢复可信的本机备份。'}
    try:
        with ZipFile(tmp,'x',compression=ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
            total=0
            for name in paths:
                p=safe(root,name);before=p.stat();h=sha256();count=0
                with p.open('rb') as src,z.open('files/'+name,'w',force_zip64=True) as dst:
                    while True:
                        chunk=src.read(1024*1024)
                        if not chunk:break
                        count+=len(chunk);total+=len(chunk)
                        if total>MAX_BYTES:raise ValueError('备份超出容量限制')
                        h.update(chunk);dst.write(chunk)
                after=p.stat()
                if before.st_size!=count or after.st_size!=count or before.st_mtime_ns!=after.st_mtime_ns:raise ValueError('备份期间文件变化，请等待任务结束后重试')
                manifest['files'].append({'path':name,'sha256':h.hexdigest(),'bytes':count})
            z.writestr('manifest.json',jsonbytes(manifest))
        # Full read-back verification before publishing.
        if verify(tmp)!=manifest:raise ValueError('备份复核不一致')
        if target.exists():raise ValueError('备份编号冲突')
        os.replace(tmp,target)
        return brief(manifest,target)|{'verified':True}
    finally:tmp.unlink(missing_ok=True)
def restore_preview(path,root=ROOT):
    m=verify(path);missing=[];same=[];conflicts=[]
    for r in m['files']:
        p=safe(root,r['path'])
        if not p.exists():missing.append(r['path'])
        elif not p.is_file() or p.stat().st_size!=r['bytes'] or hashpath(p)!=r['sha256']:conflicts.append(r['path'])
        else:same.append(r['path'])
    return {'id':m['id'],'missing':missing,'same':same,'conflicts':conflicts}
def restore_missing(path,root=ROOT):
    plan=restore_preview(path,root)
    if plan['conflicts']:raise ValueError('有内容不同的现有文件；已中止，不覆盖任何记录')
    created=[]
    try:
        with ZipFile(path) as z:
            m=getmanifest(z);by={r['path']:r for r in m['files']}
            for name in plan['missing']:
                p=safe(root,name);p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb') as out:
                    created.append(p)
                    with z.open('files/'+name) as src:shutil.copyfileobj(src,out,1024*1024)
                if hashpath(p)!=by[name]['sha256']:raise ValueError('恢复校验失败')
        return plan|{'restored':len(created)}
    except BaseException:
        for p in reversed(created):p.unlink(missing_ok=True)
        raise
def audit(root=ROOT,active=None):
    active=active or set();issues=[];records={};counts=Counter();interrupted=[]
    def issue(path,reason):issues.append({'file':path,'reason':reason})
    for f in candidates(root,False):
        if not f.endswith('.json'):continue
        try:
            v=json.loads(safe(root,f).read_text('utf8'));cat=category(f)
            if not isinstance(v,dict):raise ValueError()
            if cat in FOLDERS:
                id=Path(f).stem
                expected='dataset-'+id if cat=='dataset_records' else id
                if v.get('id')!=expected:raise ValueError()
                records[(cat,id)]=v;counts[cat]+=1
            elif cat=='library':
                if not isinstance(v.get('pages'),list) or not v.get('name'):raise ValueError()
                counts[cat]+=1
        except (OSError,ValueError,TypeError,KeyError):issue(f,'无法解析或记录 ID 不匹配')
    for (cat,id),r in records.items():
        f='private/'+cat+'/'+id+'.json'
        try:
            if cat=='training_runs':
                for ext,key in [('joblib','model_sha256'),('csv','predictions_sha256')]:
                    p=safe(root,'private/'+cat+'/'+id+'.'+ext)
                    if not p.is_file() or hashpath(p)!=r[key]:issue(f,ext+' 文件缺失或哈希不符')
            if cat=='dataset_records':
                p=safe(root,'private/'+cat+'/'+id+'.'+r['format'])
                if not p.is_file() or hashpath(p)!=r['sha256']:issue(f,'原始数据文件缺失或哈希不符')
            if cat=='workflow_runs':
                for step in r['steps']:
                    if step['state']=='done' and objhash(step['output'])!=step['summary_sha256']:issue(f,'工具摘要校验失败：'+step['tool'])
                    if step['state']=='running' and id not in active:interrupted.append({'id':id,'type':cat,'tool':step['tool']})
                src=r['manifest']['source'];p=safe(root,src['path'])
                if not p.is_file() or hashpath(p)!=src['sha256']:issue(f,'原始公开数据缺失或校验不符')
            if cat=='research_cases':
                for t in r['turns']:
                    if t['state']=='running' and id not in active:interrupted.append({'id':id,'type':cat,'tool':'case'})
                    for s in t['steps']:
                        ref=s.get('ref')
                        if ref:
                            rr=records.get(('workflow_runs',ref['run_id']),{})
                            matching=next((a for a in rr.get('steps',[]) if a['tool']==ref['tool'] and a['evidence_id']==ref['evidence_id']),None)
                            if not matching or any(matching.get(k)!=ref.get(k) for k in ('summary_sha256','result_sha256')):issue(f,'科研会话原始证据引用不一致')
            if cat=='answer_evaluations':
                for case in r.get('cases',[]):
                    if case.get('state')=='running':interrupted.append({'id':id,'type':cat,'tool':'answer'})
            if cat=='research_projects':
                mapping={'workflow':'workflow_runs','case':'research_cases','training':'training_runs','rag':'rag_evaluations','answer':'answer_evaluations'}
                for i in r['items']:
                    if i['type'] in mapping and (mapping[i['type']],i['id']) not in records:issue(f,'项目引用缺失：'+i['type'])
        except (OSError,ValueError,TypeError,KeyError):issue(f,'记录结构或关联文件异常')
    missing=sorted(x for x in PUBLIC if not safe(root,x).is_file())
    for name in missing:issue(name,'公开数据文件缺失')
    return {'checked_at':now(),'counts':dict(counts),'issues':issues,'interrupted':interrupted,
            'public_files':len(PUBLIC)-len(missing),'public_total':len(PUBLIC),'healthy':not issues and not interrupted}

