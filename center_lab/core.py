"""Read-only catalog over existing records, with local project reference collections."""
from pathlib import Path
from uuid import UUID,uuid4
from threading import RLock
from hashlib import sha256
from collections import Counter,deque
import json,os,csv,io,zipfile
from fastapi import HTTPException
from workflow_lab import router as w
from training_lab import store as training
from case_lab import core as cases
from rag_lab import evaluate as rag
from answer_lab import core as answer
from report_lab.evidence import verified_step,source_match
from signal_lab import router as signal
ROOT=w.ROOT
DIR=ROOT/'private/research_projects'
LOCK=RLock()
TYPES=('data','training','workflow','case','rag','answer')
TYPE_NAMES={'data':'公开数据','training':'模型训练','workflow':'诊断实验','case':'多轮任务','rag':'检索评估','answer':'回答评估'}
MAX_PROJECTS=100
MAX_ITEMS=60
def fail(msg,code=400):raise HTTPException(code,msg)
def uid(id):
    try:
        if not isinstance(id,str) or str(UUID(id))!=id:raise ValueError()
    except (ValueError,AttributeError,TypeError):fail('无效记录编号。')
    return id
def ref(kind,id):
    if kind not in TYPES:fail('未知记录类型。')
    if kind=='data':
        if not isinstance(id,str) or not (id.startswith('cwru-') or id.startswith('marine-')) or not id.split('-')[-1].isdigit() or len(id)>24:fail('无效公开数据编号。')
    else:uid(id)
    return {'type':kind,'id':id}
def key(r):return r['type']+':'+r['id']
def edge(kind,id,relation,**kw):return {'ref':ref(kind,id),'relation':relation,**kw}
def sorttime(x):return x.get('created') or ''
def base(kind,id,title,domain,created,state,summary,links=(),**meta):
    return {'ref':ref(kind,id),'type_label':TYPE_NAMES[kind],'title':title,'domain':domain,'created':created,'state':state,'summary':summary,'links':list(links),**meta}
def raw(kind,id):
    r=ref(kind,id)
    if kind=='data':return w.source_info(id)
    if kind=='training':
        with training.LOCK:return training.load(id)
    if kind=='workflow':
        with w.LOCK:return w.visible_record(w.load(id))
    if kind=='case':
        with cases.LOCK:return cases.checked(id)
    if kind=='rag':return rag.load(id)
    if kind=='answer':return answer.read(id)
def model_link(m,source):
    return edge('training',m['id'],'固定训练模型',expected_model_sha256=m['model_sha256'],expected_predictions_sha256=m.get('predictions_sha256'),test_source=source)
def node(kind,x):
    id=x['id'];title=TYPE_NAMES[kind];domain='general';created=x.get('created')
    if kind=='data':
        return base(kind,id,x['label'],x['kind'],None,'公开实测','公开记录 · '+str(len(x['channels']))+' 个通道',[],source_id=id,channels=x['channels'])
    if kind=='training':
        cfg=x['config'];domain=cfg['kind'];m=x['metrics'];split=x['split'];hold=cfg['hold']+' HP' if domain=='bearing' else cfg['hold']
        links=[edge('data',s['id'],'独立测试' if s['role']=='test' else '训练数据') for s in split]
        return base(kind,id,x['algorithm_name'],domain,created,'已归档' if x['converged'] else '未收敛',
            '留出 '+hold+' · '+str(m['support'])+' 个测试样本',links,hold=hold,algorithm=cfg['algorithm'],config=cfg,
            metrics={k:m[k] for k in ('accuracy','macro_f1','balanced_accuracy','support')},model_sha256=x['model_sha256'],
            predictions_sha256=x['predictions_sha256'],test_sources=[s['id'] for s in split if s['role']=='test'],train_sources=[s['id'] for s in split if s['role']=='train'])
    if kind=='workflow':
        src=x['source'];domain=src['kind'];links=[edge('data',src['id'],'实验原始记录')]
        m=x['manifest'].get('saved_model')
        if m:links.append(model_link(m,src['id']))
        states={s['tool']:verified_step(x,s['tool'])[1] for s in x['steps']}
        ok=sum(s=='verified' for s in states.values());_,rs=verified_step(x,'refs')
        q=next((s['output'] for s in x['steps'] if s['tool']=='refs' and rs=='verified'),{})
        pages=[{'name':h['name'],'title':h['title'],'page':h['page']} for h in q.get('hits',[])]
        return base(kind,id,x['question'],domain,created,'已归档' if ok==len(states) else '有未完成或不一致项',
            src['id']+' · '+str(ok)+'/'+str(len(states))+' 项摘要一致',links,source_id=src['id'],states=states,model_id=m['id'] if m else None,
            report_available=ok>0,pages=pages,retrieval=x['manifest'].get('retrieval'))
    if kind=='case':
        src=x['source'];links=[edge('data',src['id'],'会话固定数据')];m=x.get('model')
        if m:links.append(model_link(m,src['id']))
        run_ids=set()
        for t in x['turns']:
            if t.get('run_id'):run_ids.add(t['run_id'])
            for s in t['steps']:
                if s.get('ref'):run_ids.add(s['ref']['run_id'])
        links.extend(edge('workflow',r,'原始工具实验') for r in sorted(run_ids))
        return base(kind,id,x['title'],src['kind'],created,'运行中' if id in cases.ACTIVE else '已保存',
            src['id']+' · '+str(len(x['turns']))+' 轮 · '+str(len(run_ids))+' 条独立实验引用',links,source_id=src['id'],
            turn_count=len(x['turns']),model_id=m['id'] if m else None)
    if kind=='rag':
        m=x['metrics']['test']
        return base(kind,id,'RAG 原方案与混合方案评估','general',created,'已评估',
            str(m['legacy']['hit5_count'])+'/'+str(m['legacy']['n'])+' → '+str(m['hybrid']['hit5_count'])+'/'+str(m['hybrid']['n'])+' 留出题命中',
            [],library_sha256=x['library_sha256'],metrics=m,eligible=x['eligible'])
    if kind=='answer':
        m=answer.summary(x)
        return base(kind,id,'AI 回答质量与引用核验','general',created,'待真实生成' if not m['generated'] else '已记录生成',
            str(m['generated'])+'/'+str(m['total'])+' 题真实生成 · '+str(m['reviewed'])+' 题人工复核',[],library_sha256=x['library_sha256'],metrics=m)
    fail('未知记录。')
def inventory():
    nodes=[];warnings=[]
    s=signal.catalog()
    if s.get('warning'):warnings.append(s['warning'])
    for x in s['sources']:nodes.append(node('data',x))
    for kind,folder in [('training',training.DIR),('workflow',w.DIR),('case',cases.DIR),('rag',rag.DIR),('answer',answer.DIR)]:
        if not folder.exists():continue
        unread=0
        for p in folder.glob('*.json'):
            try:
                item=raw(kind,p.stem)
                if item['id']!=p.stem:raise ValueError('id mismatch')
                nodes.append(node(kind,item))
            except (OSError,ValueError,HTTPException,KeyError,TypeError,IndexError):unread+=1
        if unread:warnings.append(TYPE_NAMES[kind]+' 有 '+str(unread)+' 条归档无法读取。')
    by={key(n['ref']):n for n in nodes}
    for n in nodes:
        for l in n['links']:
            target=by.get(key(l['ref']))
            if target is None:l['state']='missing'
            elif l.get('expected_model_sha256') and (l['expected_model_sha256']!=target.get('model_sha256') or l.get('expected_predictions_sha256')!=target.get('predictions_sha256') or l['test_source'] not in target.get('test_sources',[])):l['state']='mismatch'
            else:l['state']='linked'
    return {'nodes':sorted(nodes,key=sorttime,reverse=True),'counts':dict(Counter(n['ref']['type'] for n in nodes)),'warnings':warnings}
def project_path(pid):return DIR/(uid(pid)+'.json')
def load(pid):
    p=project_path(pid)
    if not p.is_file():fail('科研项目不存在。',404)
    x=json.loads(p.read_text('utf8'))
    if x['id']!=pid:fail('项目编号不一致。')
    return x
def save(x):
    DIR.mkdir(parents=True,exist_ok=True);p=project_path(x['id']);tmp=p.with_suffix('.tmp')
    tmp.write_bytes(w.canonical(x));os.replace(tmp,p);return x
def fields(title,question,note,status):
    if status not in ('planned','active','completed'):fail('未知科研项目状态。')
    title,question,note=title.strip(),question.strip(),note.strip()
    if not 1<=len(title)<=100 or len(question)>500 or len(note)>3000:fail('项目名称 1–100 字，研究问题最多 500 字，备注最多 3000 字。')
    return {'title':title,'question':question,'note':note,'status':status}
def checked_refs(items,by,allow_missing=None):
    if not isinstance(items,list) or len(items)>MAX_ITEMS:fail('一个项目最多引用60个直接记录。')
    rows=[];seen=set()
    for v in items:
        if not isinstance(v,dict) or set(v)!= {'type','id'}:fail('无效记录引用。')
        rr=ref(v['type'],v['id']);k=key(rr)
        if k in seen:fail('项目记录重复。')
        if k not in by and k not in (allow_missing or set()):fail('引用记录不存在：'+k,404)
        seen.add(k);rows.append(rr)
    return rows
def create(title,question='',note='',status='active',items=None):
    info=fields(title,question,note,status)
    if items is None:items=[]
    inv=inventory();by={key(n['ref']):n for n in inv['nodes']}
    rows=checked_refs(items,by)
    with LOCK:
        DIR.mkdir(parents=True,exist_ok=True)
        if sum(1 for _ in DIR.glob('*.json'))>=MAX_PROJECTS:fail('本地项目已达到100个上限。')
        x={'schema':1,'id':str(uuid4()),'created':w.now(),'updated':w.now(),'revision':1,**info,'items':rows}
        return save(x)
def edit(pid,revision,title,question,note,status):
    info=fields(title,question,note,status)
    with LOCK:
        x=load(pid)
        if x['revision']!=revision:fail('项目已被更新，请刷新后修改。',409)
        return save({**x,**info,'updated':w.now(),'revision':revision+1})
def members(pid,revision,items):
    inv=inventory();by={key(n['ref']):n for n in inv['nodes']}
    with LOCK:
        x=load(pid)
        if x['revision']!=revision:fail('项目已被更新，请刷新后修改。',409)
        rows=checked_refs(items,by,{key(r) for r in x['items']})
        return save({**x,'items':rows,'updated':w.now(),'revision':revision+1})
def projects():
    if not DIR.exists():return []
    with LOCK:
        out=[]
        for p in DIR.glob('*.json'):
            try:out.append(load(p.stem))
            except (HTTPException,OSError,ValueError,TypeError,KeyError):continue
    return sorted(out,key=lambda x:x['updated'],reverse=True)
def closure(x,inv):
    by={key(n['ref']):n for n in inv['nodes']};direct={key(r) for r in x['items']};visited=set();linked=[];broken=[];edges=[]
    todo=deque(x['items'])
    while todo:
        r=todo.popleft();k=key(r)
        if k in visited:continue
        visited.add(k);n=by.get(k)
        if not n:broken.append({'ref':r,'reason':'记录不存在或不可读取'});continue
        linked.append({**n,'membership':'direct' if k in direct else 'related'})
        for l in n['links']:
            edges.append({'from':r,**l})
            if l['state']=='linked':todo.append(l['ref'])
            else:broken.append({'ref':l['ref'],'from':r,'reason':l['state']})
    return {'project':x,'nodes':linked,'edges':edges,'broken':broken,'counts':dict(Counter(n['ref']['type'] for n in linked))}
def project_detail(pid):
    with LOCK:x=load(pid)
    return closure(x,inventory())
def details(kind,id):
    r=raw(kind,id);n=node(kind,r);extra={}
    if kind=='training':
        try:training.verified_artifacts(r);extra['artifacts']='hash_match'
        except (OSError,ValueError,TypeError,KeyError):extra['artifacts']='missing_or_mismatch'
        extra['note']='只复核归档文件 SHA-256，未重新训练或加载模型。'
    elif kind=='workflow':
        extra['source_current']=source_match(r);extra['note']='工具摘要一致性不等于实测诊断正确。'
    elif kind=='case':
        with cases.LOCK:
            extra['source_current']=source_match(cases.case_source(r))
            extra['verified_refs']=sum(bool(cases.verify(r,s['ref'])[0]) for t in r['turns'] for s in t['steps'] if s.get('ref'))
            extra['total_refs']=sum(bool(s.get('ref')) for t in r['turns'] for s in t['steps'])
        extra['note']='多轮历史引用可重复指向同一原始工具计算；不会算成独立实验。'
    return {'node':n,'record':r,'verification':extra}
def csvsafe(x):return "'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x
def export(pid):
    p=project_detail(pid);records=p['nodes']
    if len(records)>250:fail('关联记录超过250个，请拆分项目后导出。')
    payload={}
    def pack(name,obj):
        payload[name]=json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False).encode('utf8')
    pack('project.json',p['project']);pack('lineage.json',{'edges':p['edges'],'broken':p['broken'],'counts':p['counts']})
    f=io.StringIO(newline='');writer=csv.writer(f);writer.writerow(['type','id','title','domain','created','membership','state','summary'])
    errors=[]
    for n in records:
        r=n['ref']
        writer.writerow([csvsafe(v) for v in (r['type'],r['id'],n['title'],n['domain'],n['created'],n['membership'],n['state'],n['summary'])])
        try:pack('records/'+r['type']+'/'+r['id']+'.json',raw(r['type'],r['id']))
        except (OSError,HTTPException,ValueError,TypeError,KeyError) as ex:errors.append({'ref':r,'error':type(ex).__name__})
    payload['inventory.csv']=f.getvalue().encode('utf-8-sig')
    pack('export_status.json',{'record_errors':errors,'snapshot_at':w.now(),'note':'Project index and archived JSON only; not a raw-data or model backup.'})
    payload['README.txt']='FaultLab 科研项目索引包。含明确引用、关联记录和原始归档 JSON 快照。未包含原始 MAT/CSV、训练模型二进制、API 密钥、已生成报告图像或会话浏览器数据。科研报告可在原平台按诊断实验编号生成。摘要和文件哈希非防篡改签名；不等于复现或现场验证。\n'.encode('utf8')
    if sum(len(v) for v in payload.values())>50*1024*1024:fail('项目快照超过50 MB，请拆分导出。')
    pack('sha256_manifest.json',{k:sha256(v).hexdigest() for k,v in payload.items()})
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in payload.items():z.writestr(k,v)
    b.seek(0);return b
