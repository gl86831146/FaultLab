// Browser-independent interaction smoke. Canvas methods are captured, not rasterized.
const assert=require('assert'),fs=require('fs'),vm=require('vm');
class Node{
 constructor(id='',tag='div'){this.id=id;this.tag=tag;this.dataset={};this.children=[];this.value='';this.hidden=false;this.checked=false;this.clientWidth=920;this.clientHeight=235;this.files=[];this.max='';this.disabled=false;this.draws=0}
 set textContent(v){this._text=v} get textContent(){return this._text||''}
 append(...nodes){this.children.push(...nodes);for(const n of nodes)if(n.id)nodesById[n.id]=n}
 replaceChildren(...nodes){this.children=[];this.append(...nodes);if(this.tag==='select')this.value=nodes[0]?.value||''}
 getClientRects(){return [{}]}
 getContext(){return new Proxy({}, {get:(_,k)=>()=>{this.draws++},set:()=>true})}
 dispatchEvent(){}
}
const nodesById=Object.fromEntries([...fs.readFileSync(__dirname+'/page.html','utf8').matchAll(/<(\w+)\b[^>]*?\bid="([^"]+)"/g)].map(m=>[m[2],new Node(m[2],m[1])]));
for(const [k,v] of Object.entries({'sl-start':'0','sl-count':'4096','sl-window':'512','sl-fs':'12000','sl-k':'3','sl-alpha':'2000','sl-col':'1','sl-rpm':'1800','sl-n':'8','sl-d':'8','sl-D':'40','sl-angle':'0'}))nodesById[k].value=v;
for(const id of ['scope','prompt'])nodesById[id]=new Node(id);
let saved,ask=false,fetches=0;
const data=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const context={console,Number,Math,Event,FormData,devicePixelRatio:1,location:{protocol:'http:'},
 document:{getElementById:id=>nodesById[id]||null,createElement:tag=>new Node('',tag)},
 window:{addEventListener(){}},Option:class{constructor(text,value){this.text=text;this.value=value}},
 requestAnimationFrame:f=>f(),saveReport:r=>saved=r,newChat:()=>ask=true,
 fetch:async (path,opts)=>({ok:true,json:async()=> {
  fetches++;
  if(path.endsWith('catalog'))return data.catalog;
  if(path.endsWith('frequencies'))return data.markers;
  return opts.body.get('source').startsWith('marine')?data.marine:data.bearing;
 }})
};
const q=id=>nodesById['sl-'+id];
(async()=>{
 vm.runInNewContext(fs.readFileSync(__dirname+'/panel.js','utf8'),context);
 await new Promise(r=>setImmediate(r));
 assert.equal(q('src').value,'cwru-105');
 q('vmd').checked=true;await q('run').onclick();
 assert(q('status').textContent.startsWith('分析完成'));
 assert.equal(q('mode-plots').children.length,3);
 assert(q('stft').draws>100);
 assert(q('fft').draws>100);
 await q('marker-run').onclick();assert(q('markers').textContent.includes('BPFO'));
 q('save').onclick();assert(saved.answer.includes('VMD')&&saved.answer.includes('理论频率'));
 q('ai').onclick();assert(ask&&nodesById.prompt.value.startsWith('结合故障文献'));
 q('src').value='marine-0';q('src').onchange();await q('run').onclick();
 assert(q('spectral').hidden);assert(q('description').textContent.includes('原始时间戳'));
 assert.equal(fetches,4);
 console.log('JS interaction smoke OK (mock DOM/canvas, real API payloads)');
})().catch(e=>{console.error(e);process.exit(1)});
