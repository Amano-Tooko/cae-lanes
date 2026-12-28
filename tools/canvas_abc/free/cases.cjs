const fs=require('node:fs'),path=require('node:path')
const F=require('./core.js')
const out=path.join(__dirname,'../../../build/abc/free')
fs.mkdirSync(out,{recursive:true})
const bytes=fs.readFileSync(path.join(out,'../fem/band.wasm'))
;(async()=>{
 for(const name of ['strip','disp','total','offset','bracket','slope','arc','zone']){
   let m=F.example(name==='zone'?'offset':name)
   if(name==='zone')m.zone=[42,14,12]
   const t=Date.now()
   try{
     const data=await F.run(bytes,m)
     const r=data.results.at(-1)
     console.log(name,Date.now()-t,r.X.length,r.applied,r.probe,data.review.checks,data.review.mesh,data.review.changes.at(-1))
     fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(data))
   }catch(e){console.log(name,e.message);process.exitCode=1}
 }
})()
