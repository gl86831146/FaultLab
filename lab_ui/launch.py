from pathlib import Path
here=Path(__file__).resolve().parent
def build(source):
    expected=['id="messages"','id="report"','id="history"','function navigate()', 'function reply(m)', 'function show()', 'function send()', 'function historyView()', "function paint()", "id=\"include\"", "id=\"recent\""]
    if not all(x in source for x in expected): raise RuntimeError('界面版本不同，未修改原项目。请提供 index.html 核对。')
    def inject(a,b):
        nonlocal source
        if a not in source:raise RuntimeError('未找到界面标记 '+a+'，请提供 index.html 核对。')
        source=source.replace(a,b,1)
    inject('<a href="#papers">','<a href="#experiment">分类实验</a><a href="#reports">分析报告</a><a href="#papers">')
    inject('</main>',(here/'extra.html').read_text('utf8')+'</main>')
    inject('</style>',(here/'extra.css').read_text('utf8')+'</style>')
    inject('<section id="params">','<section class="row" id="labtools"><button id="inspect" class="primary">生成本地分析</button><button id="saveRun">保存检测报告</button><small>仅在本机处理 · 可继续向 AI 提问</small></section><section id="params">')
    inject('<div id="meta"></div>','<div id="meta"></div><div id="compare" class="tablebox"></div>')
    inject('data=result;data.kind=k','data=result;data.kind=k;data.demo=demo')
    inject(' draw()\n}', ' compareRun();draw()\n}')
    inject('function reset(){ticket++;',"function reset(){ticket++;$('include').checked=false;$('attached').hidden=true;")
    inject("if(current.hash==='#history')historyView()","if(current.hash==='#history')historyView()\n if(current.hash==='#reports')showReports()")
    inject("sessionStorage.getItem('faultChats')","localStorage.getItem('faultChats')||sessionStorage.getItem('faultChats')")
    inject("sessionStorage.setItem('faultChats',JSON.stringify(sessions.slice(0,25)))","localStorage.setItem('faultChats',JSON.stringify(sessions.slice(0,25)));sessionStorage.removeItem('faultChats')")
    source=source.replace('本次标签页记录','本浏览器对话 · 最近 25 个').replace('此标签页还没有问答记录','本浏览器还没有问答记录').replace('清除本标签页','清除此浏览器').replace('对话仅保存在当前标签页','对话与摘要保存在当前浏览器')
    inject("const actions=el('div','actions')","""if(m.snapshot){const d=el('details');d.append(el('summary','','本轮检测数据 · '+m.snapshot.selected),info(m.snapshot));box.append(d)}
 const actions=el('div','actions')
 if(answerReportable(m)){
 if(active?.diagnosis){
 const owner=active
 actions.append(button('保存整份报告',()=>saveCase(owner.diagnosis,owner),'papers'))
 }else actions.append(button('保存报告',()=>saveReport({...m,title:m.q.slice(0,55)}),'papers'))
 }""")
    inject("meta=el('div','meta','FaultLab')","meta=el('div','meta',m.local?'FaultLab · 本地分析':'FaultLab')")
    a=source.index(" let summary=''",source.index('async function send()'))
    b=source.index(' if(diagnostic&&last.length)',a)
    source=source[:a]+""" const snap=!diagnostic&&$('include').checked?snapshot():null
 let summary=diagnostic?caseText(diagnostic):snap?brief(snap).slice(0,260):''
"""+source[b:]
    inject('await completeAnswer(pending,b,context,null)','await completeAnswer(pending,b,context,snap)')
    inject("x.answer.slice(0,110)","(x.local?'检测结果请以本轮勾选的摘要为准':x.answer.slice(0,90))")
    inject('window.onhashchange=navigate;', (here/'extra.js').read_text('utf8')+'\nwindow.onhashchange=navigate;')
    return source

