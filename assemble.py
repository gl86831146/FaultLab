from pathlib import Path
def read(name):return Path(name).read_text('utf-8-sig')
p=Path('shell.html')
if not p.exists():p.write_text(read('index.html'),'utf8')
s=read('shell.html')
def splice(a,b,t):
    global s
    start=s.index(a)
    s=s[:start]+t+s[s.index(b,start):]
splice('<header>', '<main>', '''<header id="appSidebar"><b><i data-icon="pulse"></i>FaultLab</b><button id="new"><i data-icon="plus"></i>新建对话</button><nav>
<a href="#chat">智能问答</a><a href="#kb">文献检索</a><a href="#detect">故障检测</a><a href="#papers">文献管理</a><a href="#graphview">文献关联图</a><a href="#history">问答记录</a><a href="#settings">模型与服务</a></nav><div id="recent"></div><small id="health">正在连接本地服务</small></header>''')
s=s.replace('</style>',read('conversation.css')+'</style>').replace("$('include').checked=true","$('include').checked=true;$('attached').hidden=false")
splice('<section id="kb">','</main>',read('conversation.html'))
splice(" const nav=$('links')",' hits.forEach((h,i)=>{\n let block','')
s=s.replace('block.append(heading,tag,p);',"""block.append(heading,tag,p,button('带着问题去对话',()=>{newChat();$('prompt').value=$('q').value;$('scope').value=$('filter').value}));""")
s=s.replace("['upload','ask','generate']","['upload','ask']").replace("$('generate').disabled=true","$('send').disabled=true").replace("window.offline=v.offline","put('total',v.files.length);window.offline=v.offline")
splice(" if(!ai)return put('answer'", "$('q').onkeydown", """ put('answer','找到 '+hits.length+' 条原文 · 按相关性排序')
})}
$('ask').onclick=()=>query(false)
""")
splice('let logs=[]','function lost()',read('agent_lab/review.js')+'\n'+read('conversation.js')+'\n')
start=s.index('function lost()')
s=s[:start]+s[start:s.index('function historyView()',start)]+s[s.index("$('test').onclick"):]
s=s.replace("$(a.hash==='#chat'?'kb':a.hash.slice(1))","$(a.hash.slice(1))").replace(" put('heading',current.textContent)"," document.body.classList.toggle('chatting',current.hash==='#chat');put('heading',current.textContent);if(current.hash==='#chat')paint()")
from lab_ui.launch import build
import json
s=build(s)
s=s.replace("location.hash='chat';$('include').checked=true","newChat();$('include').checked=true")

agent=Path('agent_lab')
diesel_metrics=json.loads(read('diesel_lab/metrics.json'))
columns=diesel_metrics['features']
trial_list=[dict(name=r['name'],n=sum(r[k] for k in ('tn','fp','fn','tp'))) for r in diesel_metrics['rows']]
agent_js=read(agent/'page.js').replace('AG_COLUMNS',json.dumps(columns)).replace('DS_TRIALS',json.dumps(trial_list))
s=s.replace('<a href="#kb">','<a href="#agent">自动诊断</a><a href="#kb">',1)
s=s.replace('const paths={',"const paths={agent:'M12 2v20M2 12h20M5 5l14 14M5 19L19 5',",1)
s=s.replace('</main>',read(agent/'page.html').replace('<!--DS_PICKER-->',read(agent/'library.html'))+'</main>',1)
s=s.replace('</style>',read(agent/'page.css')+'</style>',1)
s=s.replace('window.onhashchange=navigate;',agent_js+'\nwindow.onhashchange=navigate;',1)
assert s.count('id="agent"')==1 and 'href="#agent"' in s

marine=Path('diesel_lab')
if (marine/'metrics.json').exists():
    metrics=json.loads(read(marine/'metrics.json'))
    panel=read(marine/'panel.js').replace('MARINE_DATA',json.dumps(metrics).replace('<',r'\u003c'))
    s=s.replace('<a href="#reports">','<a href="#marine">柴油机实验</a><a href="#reports">',1)
    s=s.replace('</main>',read(marine/'panel.html')+'</main>',1)
    s=s.replace('window.onhashchange=navigate;',panel+'\nwindow.onhashchange=navigate;',1)
    assert s.count('id="marine"')==1 and 'id="marineRows"' in s

cache=Path('cwru_lab/benchmark.json')
summary=None
if cache.exists():
    data=json.loads(cache.read_text('utf8'))
    summary={key:data[key] for key in ('results','mean','macro')}
s=s.replace('/*BENCHMARK*/null',json.dumps(summary).replace('<',r'\u003c'))
from research.integrate import inject
s=inject(s)
from signal_lab.install import inject as inject_signal
s=inject_signal(s)
from workflow_lab.integrate import inject as inject_workflow
s=inject_workflow(s)
from report_lab.integrate import inject as inject_report
s=inject_report(s)
from dataset_lab.integrate import inject as inject_dataset
s=inject_dataset(s)
from training_lab.integrate import inject as inject_training
s=inject_training(s)
from rag_lab.integrate import inject as inject_rag
s=inject_rag(s)
from answer_lab.integrate import inject as inject_answer
s=inject_answer(s)
from case_lab.integrate import inject as inject_case
s=inject_case(s)
from center_lab.integrate import inject as inject_center
s=inject_center(s)
from workbench_lab.integrate import inject as inject_workbench
s=inject_workbench(s)
from acceptance_lab.integrate import inject as inject_acceptance
s=inject_acceptance(s)
from maintenance_lab.integrate import inject as inject_maintenance
s=inject_maintenance(s)
from release_lab.integrate import inject as inject_release
s=inject_release(s)
from ui_shell.integrate import inject as inject_ui_shell
s=inject_ui_shell(s)
output=Path('index.html')
tmp=output.with_suffix('.html.new')
tmp.write_text(s,'utf8')
tmp.replace(output)







