// Strict 2D ASCII DXF subset. No INSERT resolution, code execution or access to external files.
const FlatDXF=(()=>{
  const need=(ok,message)=>{if(!ok)throw Error(message)}
  const units={1:['in',25.4],2:['ft',304.8],4:['mm',1],5:['cm',10],6:['m',1000]}
  function num(value){
    need(/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value)&&Number.isFinite(+value),'DXF 数值缺失或非法。')
    return +value
  }
  function read(source){
    need(source.length<=2097152&&!source.includes('\0'),'仅接收 2 MiB 内的文本 DXF。')
    const raw=source.replace(/^\uFEFF/,'').trimEnd().split(/\r\n|\n|\r/)
    need(raw.length%2===0&&raw.length<=200000,'DXF 组码不完整或超过 10 万组。')
    const pairs=[]
    for(let i=0;i<raw.length;i+=2){
      const key=raw[i].trim()
      need(/^\d{1,4}$/.test(key),'DXF 组码无效。')
      if(+key!==999)pairs.push([+key,raw[i+1].trim().toUpperCase()])
    }
    let section='',entity,ended=false,found=false,unit=null
    const items=[]
    for(let i=0;i<pairs.length;i++){
      const [k,v]=pairs[i]
      if(k===0&&v==='SECTION'){
        need(!section&&pairs[i+1]?.[0]===2,'DXF 段结构有误。')
        section=pairs[++i][1]
        if(section==='ENTITIES'){need(!found,'重复实体段。');found=true}
      }else if(k===0&&v==='ENDSEC'){
        need(section,'多余的段结束。');section='';entity=null
      }else if(k===0&&v==='EOF'){
        need(!section&&i===pairs.length-1,'文件结束位置错误。');ended=true
      }else if(section==='HEADER'&&k===9&&v==='$INSUNITS'){
        need(unit===null&&pairs[i+1]?.[0]===70,'图纸单位矛盾。')
        unit=num(pairs[++i][1])
        need(unit===0||Object.hasOwn(units,unit),'不支持此单位，请另存为毫米。')
      }else if(section==='ENTITIES'){
        if(k===0){
          need(items.length<110,'图元过多，请仅保留零件轮廓。')
          entity={type:v,pairs:[]};items.push(entity)
        }else{
          need(entity,'实体缺少类型。')
          entity.pairs.push([k,v])
        }
      }else need(section,'存在未归属数据。')
    }
    need(ended&&found&&items.length,'DXF 截断或没有几何实体。')
    return {unit:unit||0,items}
  }
  function build(doc,code,tol,F){
    need(Object.hasOwn(units,code)&&(!doc.unit||doc.unit===code),'请确认原图单位。')
    need([0,.01,.05].includes(tol),'端点公差不在允许范围。')
    const [name,scale]=units[code],edges=[],circles=[],eps=1e-8
    let repairs=0,duplicates=0,largest=0
    const gap=F.dist,point=(x,y)=>[x*scale,y*scale]
    function edge(a,b,bulge=0){
      need(gap(a,b)>eps,'存在零长边，请清理。')
      need(Math.abs(bulge)<=1+1e-12,'单弧不能超过半圆，请拆成小弧。')
      const same=(a,b)=>gap(a,b)<=eps
      if(edges.some(([p,q,t])=>(same(a,p)&&same(b,q)&&Math.abs(t-bulge)<1e-12)||
                               (same(a,q)&&same(b,p)&&Math.abs(t+bulge)<1e-12))){
        duplicates++;return
      }
      need(edges.length<80,'最多 80 条外边。')
      edges.push([a,b,bulge])
    }
    for(const {type,pairs} of doc.items){
      const get=(k,d)=>{
        const rows=pairs.filter(row=>row[0]===k)
        need(rows.length<=1,'DXF 重复字段 '+k)
        return rows.length?num(rows[0][1]):d===undefined?num(''):d
      }
      need(['LINE','LWPOLYLINE','ARC','CIRCLE'].includes(type),'不支持 '+type.slice(0,30)+'。请仅导出模型空间的轮廓，不含标注或块。')
      need([30,31,38,39,67,210,220,60].every(k=>get(k,0)===0)&&get(230,1)===1,'请使用 XY 平面零标高的可见二维线。')
      if(type==='LWPOLYLINE'){
        const flags=get(70,0),vs=[]
        need([0,1,128,129].includes(flags)&&get(43,0)===0,'不支持带宽多段线或特殊标记。')
        for(const [k,v] of pairs){
          if(k===10)vs.push({10:num(v)})
          if(k===20||k===42){
            const p=vs.at(-1)
            need(p&&!Object.hasOwn(p,k),'多段线坐标或弧度有误。');p[k]=num(v)
          }
          if(k===40||k===41)need(num(v)===0,'不能将宽线当作零宽轮廓。')
        }
        need(vs.length===get(90)&&vs.length>=2&&vs.length<=81&&vs.every(v=>20 in v),'多段线顶点数量不符。')
        const P=vs.map(v=>point(v[10],v[20]))
        for(let i=0;i+1<P.length;i++)edge(P[i],P[i+1],vs[i][42])
        if(flags&1){
          if(gap(P[0],P.at(-1))<=eps){need(!vs.at(-1)[42],'末弧退化。');duplicates++}
          else edge(P.at(-1),P[0],vs.at(-1)[42])
        }else need(!vs.at(-1)[42],'开放多段线末弧缺少终点。')
        continue
      }
      const a=point(get(10),get(20))
      if(type==='LINE'){edge(a,point(get(11),get(21)));continue}
      const r=get(40)*scale
      need(r>.05&&r<=5000,'圆或弧半径超范围。')
      if(type==='CIRCLE'){circles.push([...a,r]);continue}
      const start=get(50),end=get(51)
      const sweep=((end-start)%360+360)%360
      need(sweep>0&&Math.max(Math.abs(start),Math.abs(end))<=360,'圆弧角度无效。')
      const count=Math.ceil(sweep/90),rad=Math.PI/180
      const at=i=>a.map((x,j)=>x+r*(j?Math.sin:Math.cos)((start+sweep*i/count)*rad))
      for(let i=0;i<count;i++)edge(at(i),at(i+1),Math.tan(sweep*rad/(4*count)))
    }
    const model=F.base()
    model.closed=true
    if(edges.length){
      // Prefer exact mates. Only merge a uniquely paired free endpoint and disclose each repair.
      const ends=edges.flatMap(([a,b])=>[a,b]),mate=ends.map(()=>-1)
      for(const tolerance of [eps,tol]){
        const free=ends.map((_,i)=>i).filter(i=>mate[i]<0)
        const candidates=free.map(i=>free.filter(j=>i!==j&&gap(ends[i],ends[j])<=tolerance))
        need(!candidates.some(a=>a.length>1),'端点分叉或容差内有多种连接，请先修图。')
        for(const [idx,i] of free.entries()){
          const j=candidates[idx][0]
          if(j===undefined||j<i)continue
          need((i>>1)!==(j>>1),'公差会折叠短边。')
          mate[i]=j;mate[j]=i
          const delta=gap(ends[i],ends[j])
          if(delta>eps){repairs++;largest=Math.max(largest,delta)}
          ends[i]=ends[j]=ends[i].map((x,k)=>(x+ends[j][k])/2)
        }
      }
      need(!mate.includes(-1),'轮廓有断口。请检查端点或调整合并公差。')
      let i=0
      do{
        const a=ends[i],b=ends[i^1],bulge=edges[i>>1][2]*(i%2?-1:1)
        model.pts.push(bulge?[...a,gap(a,b)*bulge/2]:a)
        i=mate[i^1]
      }while(i!==0&&model.pts.length<=edges.length)
      need(i===0&&model.pts.length===edges.length,'有多个回路。仅接受一个外轮廓与 CIRCLE 圆孔。')
    }else{
      need(circles.length,'没有可导入的外轮廓。')
      circles.sort((a,b)=>b[2]-a[2]);model.round=circles.shift()
    }
    model.holes=circles
    const g=F.geometry(model)
    model.sourceDXF={unit:name,scale,toleranceMM:tol,repairs,largestGapMM:largest,duplicates}
    return {model,g}
  }
  return {read,build,units}
})()
if(typeof module!=='undefined')module.exports=FlatDXF
