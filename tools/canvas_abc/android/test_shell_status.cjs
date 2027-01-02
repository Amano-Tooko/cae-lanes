const assert=require('node:assert/strict'),fs=require('node:fs')
const src=fs.readFileSync(__dirname+'/licensed.js','utf8')
const start=src.indexOf('  function shellStatus('),end=src.indexOf('  function shellDetail(')
assert(start>0&&end>start)
const status=new Function('L','text',src.slice(start,end)+';return shellStatus')((a,b)=>a,String)
const good={state:'completed',phase:'done',exitCode:0,artifacts:'complete',proof:'digest',summary:{inp:'digest'}}
const recovery={...good,phase:'recovered',originalState:'failed',summary:{...good.summary,recovered:true}}
for(const [j,label] of [[good,'结果读取成功'],[{...good,fromHistory:true},'已完成 · 原单查回'],[{...recovery,fromHistory:true},'原单恢复 · 首次读取失败'],[recovery,'原单恢复 · 首次读取失败'],[{...good,state:'failed',phase:'read'},'结果读取失败'],[{...good,state:'failed',exitCode:1},'任务失败'],[{...good,proof:'wrong'},'结果未核实'],[{...recovery,originalState:null},'来源未核实']]){
  assert.equal(status(j),label)
  console.log(label)
}
