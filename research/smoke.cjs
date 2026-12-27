const assert=require('assert'),fs=require('fs')
let saved,ids={}
function el(tag,cls,text){return {value:'1',text,children:[],append(...a){this.children.push(...a)},prepend(...a){this.children.unshift(...a)},replaceChildren(...a){this.children=a},dispatchEvent(){}}}
const $=id=>ids[id]??=el(),button=(text,click)=>({text,click}),Option=function(){},pct=v=>(100*v).toFixed(1)+'%',table=(h,r)=>r,saveReport=v=>saved=v,newChat=()=>{}
const d=JSON.parse(fs.readFileSync(__dirname+'/results.json','utf8'))
eval(fs.readFileSync(__dirname+'/panel.js','utf8').replace('COMPARE_RESULTS',JSON.stringify(d)))
const [, ,tools,area]=$('experiment').children[0].children
const [pick,save,ask]=tools.children
for(const gain of [1,.5,2]){
 pick.value=gain;pick.onchange();assert.equal(area.children[0].length,5)
 save.click();assert(saved.answer.includes('1D-CNN-RMS'))
 ask.click();assert($('prompt').value.includes('LSTM-RMS'))
}
console.log('OK')
