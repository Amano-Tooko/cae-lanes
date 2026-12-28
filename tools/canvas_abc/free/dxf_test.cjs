'use strict'
const assert=require('node:assert/strict')
const dxf=require('./dxf.js'),F=require('./core.js')
const fs=require('node:fs'),path=require('node:path')
const folder=path.join(__dirname,'../../../build/abc/cad04')
fs.mkdirSync(folder,{recursive:true})
const file=(body,unit=4)=>[0,'SECTION',2,'HEADER',9,'$INSUNITS',70,unit,0,'ENDSEC',
  0,'SECTION',2,'ENTITIES',...body,0,'ENDSEC',0,'EOF',''].join('\n')
const L=(x,y,X,Y)=>[0,'LINE',8,'0',10,x,20,y,11,X,21,Y]
const C=(x,y,r)=>[0,'CIRCLE',8,'0',10,x,20,y,40,r]
const poly=[0,'LWPOLYLINE',8,'0',90,4,70,1,10,0,20,0,10,120,20,0,10,120,20,40,10,0,20,40]
const two=(gap=0)=>[...L(35,0,35,45),...L(90,5,85,45),...L(85,45,35,45),
   ...L(35,gap,90,5),...C(65,30,7.0711),...C(50,15,7.0711)]
const repair=[...two(.006),...L(35,45,35,0)]
const build=(body,t=0)=>dxf.build(dxf.read(file(body)),4,t,F).model
assert.deepEqual(build(two()).pts,[[35,0],[35,45],[85,45],[90,5]])
const fixed=build(repair,.01)
assert.equal(fixed.sourceDXF.repairs,1)
assert.equal(fixed.sourceDXF.duplicates,1)
assert.equal(fixed.pts[0][1],.003)
assert.deepEqual(build([...C(0,0,2),...C(0,0,18)]).round,[0,0,18])
const arc=build([...L(0,0,0,10),...L(0,10,10,10),...L(10,0,0,0),0,'ARC',10,10,20,5,40,5,50,270,51,90])
assert.equal(arc.pts.length,5)
assert.ok(arc.pts[2][2]<0&&Math.abs(F.geometry(arc).span-15)<1e-7)
const semi=build([...poly,42,.5])
assert.equal(semi.pts[3][2],10)
assert.equal(dxf.build(dxf.read(file(poly,0)),1,0,F).model.pts[1][0],3048)
let negative=0
for(const body of [repair,two(.06),[...two(),...L(35,0,75,40)], [...poly,...C(60,40,5)],
  [...poly,...C(50,10,3),...C(52,10,3)], [...poly,0,'INSERT',2,'HOLE'],[...poly,0,'SPLINE'],
  [...poly,38,12],[...poly,230,-1],[...poly,43,2],[...poly,42,1.5],[...poly,42,'NaN'],
  [...two(),...L(120,10,121,10),...L(121,10,121,15),...L(121,15,120,10)],
  [...poly,0,'LINE',10,0,20,0,11,0,21,0]]){
  assert.throws(()=>build(body));negative++
}
assert.throws(()=>dxf.read(file(poly).slice(0,-5)))
assert.throws(()=>dxf.read(file(poly,3)))
assert.throws(()=>dxf.read('AutoCAD Binary DXF\0'))
assert.throws(()=>dxf.build(dxf.read(file(poly,0)),0,0,F))
assert.throws(()=>dxf.build(dxf.read(file(poly,4)),1,0,F))
for(const [name,body,unit] of [['plate',two(),4],['repair',repair,4],['plain',poly,0],['branch',[...two(),...L(35,0,0,0)],4]])
  fs.writeFileSync(path.join(folder,name+'.dxf'),file(body,unit))
console.log('DXF_OK reversed, duplicate, repair, polyline, circular, arc, bulge, units;',negative+5,'rejected')
