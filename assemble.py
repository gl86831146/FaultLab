"""Build the single-file UI from frontend sources and feature modules."""
import json
from pathlib import Path

ui = Path('frontend')


def read(name):
    return Path(name).read_text('utf-8-sig')


def insert_once(source, marker, value):
    if source.count(marker) != 1:
        raise ValueError(f'Expected one UI marker {marker!r}, found {source.count(marker)}')
    return source.replace(marker, value, 1)


def render_shell():
    page = read(ui / 'shell.html')
    styles = read(ui / 'base.css') + read(ui / 'conversation.css')
    chat = read('agent_lab/review.js') + '\n' + read(ui / 'conversation.js')
    script = insert_once(read(ui / 'app.js'), '/* chat scripts */', chat)
    page = insert_once(page, '/* styles */', styles)
    page = insert_once(page, '<!-- conversation -->', read(ui / 'conversation.html'))
    return insert_once(page, '/* application */', script)


s = render_shell()
from lab_ui.launch import build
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
    metrics=diesel_metrics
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
from adaptive_lab.integrate import inject as inject_adaptive
s=inject_adaptive(s)
from release_lab.integrate import inject as inject_release
s=inject_release(s)
from graph_lab.integrate import inject as inject_graph
s=inject_graph(s)
from semantic_lab.integrate import inject as inject_semantic
s=inject_semantic(s)
from ui_shell.integrate import inject as inject_ui_shell
s=inject_ui_shell(s)
bar='<span class="end" id="model"></span></div>'
assert s.count(bar)==1
s=s.replace(bar,bar[:-6]+'<a id="account-entry" href="/account">个人空间</a></div>',1)
s = insert_once(s, '</style>', read(ui / 'account.css') + '</style>')
from theme_lab.integrate import inject as inject_theme
s=inject_theme(s)
output=Path('index.html')
tmp=output.with_suffix('.html.new')
tmp.write_text(s,'utf8')
tmp.replace(output)
