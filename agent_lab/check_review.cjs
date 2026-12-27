const fs=require('fs'),assert=require('assert/strict')
const script=fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]
const take=(start,end)=>{const a=script.indexOf(start),b=script.indexOf(end,a+1);assert(a>=0&&b>a,start);return script.slice(a,b)}
const data={},body=[],location={},local=new Map()
let active=null,sessions=[],pending=null,saved=null
const store={getItem:k=>local.get(k),setItem:(k,v)=>local.set(k,v),removeItem:k=>local.delete(k)}
const localStorage=store,sessionStorage={removeItem(){}},window={alert:m=>{throw Error(m)}}
function el(tag,cls,text=''){
 return {tag,cls,text,value:'',style:{},children:[],checked:false,disabled:false,classList:{toggle(){}},append(...a){this.children.push(...a)},replaceChildren(...a){this.children=a},get firstElementChild(){return this.children[0]},setAttribute(k,v){this[k]=v},click(){this.onclick()},closest(){return this},dispatchEvent(){},focus(){}}
}
const $=id=>data[id]??=el('div'),button=(t,fn)=>Object.assign(el('button','',t),{onclick:fn}),put=(id,t)=>$(id).text=t
const fetch=async (path,opts)=>{
 assert.equal(path,'/ask')
 body.push(Object.fromEntries(opts.body.entries()))
 return {ok:true,json:async()=>({answer:'模拟的第 '+body.length+' 轮回答 [1]',hits:[{title:'来源',page:body.length,text:'验证片段'}]})}
}
function paint(){caseDock()}
function saveReport(r){saved=r}
const extracted=[take('function caseTopics','const paths='),take('function remember()',"$('clear').onclick"),take('function newChat()',"$('new').onclick"),take('async function send()', "$('send').onclick"),take('function table(', 'function ranges(')].join('\n')
const test=async()=>{
 const b=await demo('bearing'),d=await demo('diesel')
 caseStart(b)
 assert(b.hits.length>0)
 assert(caseTopics(b).some(t=>t.indices.length))
 $('caseNotes').oninput({target:{value:'不外发备注'}})
 openCase(b)
 await send()
 assert(body[0].summary.includes('内圈'))
 assert(!body[0].summary.includes('不外发备注'))
 $('prompt').value='为什么？'
 await send()
 assert(body[1].summary.includes('上次问答')&&body[1].summary.includes('内圈'))
 assert(!body[1].summary.includes('[1]'))
 $('caseSave').click()
 assert(saved.turns.length===2&&saved.diagnosis.notes==='不外发备注')
 assert(caseReport(saved).children.length>15)
 newChat();$('prompt').value='普通对话';await send()
 assert(!body[2].summary)
 caseStart(d);openCase(d);await send()
 assert(body[3].summary.includes('柴油机')&&!body[3].summary.includes('内圈'))
 sessions=JSON.parse(local.get('faultChats'))
 historyView()
 $('log').children.find(i=>i.text.includes('内圈')).click()
 $('prompt').value='怎么复核？';await send()
 assert(body[4].summary.includes('内圈')&&!body[4].summary.includes('柴油机'))
 assert(active.turns.length===3)
 $('caseExit').click()
 assert(!active&&!$('scope').disabled)
 console.log('5 simulated asks, evidence graph, local notes, restored sessions, reports and device isolation OK')
}
async function demo(kind){
 const f=new FormData()
 f.append('demo',kind)
 const r=await globalThis.fetch('http://127.0.0.1:8766/agent/run',{method:'POST',headers:{'X-Local':'1'},body:f})
 assert(r.ok)
 return await r.json()
}
eval(extracted+'\n('+test.toString()+')()').catch(e=>{console.error(e);process.exitCode=1})

