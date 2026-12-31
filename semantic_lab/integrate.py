from pathlib import Path
HERE=Path(__file__).resolve().parent
def inject(s):
    option='<option value="graph">GraphRAG 图谱检索</option>'
    assert s.count(option)==2
    s=s.replace(option,option+'<option value="semantic" disabled>语义融合 · 待准备</option>')
    def put(a,b):
        nonlocal s
        assert s.count(a)==1,(a,s.count(a))
        s=s.replace(a,b,1)
    put('if(h.graph_origin||h.auto_route)d.append(kgHit(h));body.append(d)',
        'if(h.graph_origin||h.auto_route)d.append(kgHit(h));if(h.retriever==="e5-rrf-crossencoder-v1")d.append(semHit(h));body.append(d)')
    put('if(h.graph_origin||h.auto_route)block.append(kgHit(h));block.append(button(',
        'if(h.graph_origin||h.auto_route)block.append(kgHit(h));if(h.retriever==="e5-rrf-crossencoder-v1")block.append(semHit(h));block.append(button(')
    put('const actions=el(\'div\',\'actions\')',
        'if(m.hits?.some(h=>h.retriever==="e5-rrf-crossencoder-v1"))box.append(el("p","kg-response-note","语义融合 · E5 向量召回 / 多路融合 / 交叉编码重排序"));const actions=el(\'div\',\'actions\')')
    put('<aside class="rag-caution">',(HERE/'panel.html').read_text('utf8')+'<aside class="rag-caution">')
    put('</style>','#sem-panel>summary{cursor:pointer;font-weight:600}#sem-result{overflow-x:auto}#sem-result table{width:100%}.sem-hit{display:block;margin:4px 0;color:#53647a}</style>')
    put('window.onhashchange=navigate;', (HERE/'page.js').read_text('utf8')+'\nwindow.onhashchange=navigate;')
    s=s.replace('V1.3 召回排名','召回 / 排序名次')
    return s
