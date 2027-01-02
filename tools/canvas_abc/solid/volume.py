"""Typed, closed triangular boundary to a checked C3D4 solid. No paths from the client."""
from collections import defaultdict
from pathlib import Path
import json
import math
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from cae_lanes import calculix

LEVELS=(5,8,12)
DENSE=(8,12,18)


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def validate(req):
    need(type(req) is dict and set(req)-{'dense'}=={'v','t','fix','load','force','E','nu','volume','refine'},'请检查三维参数。')
    def number(x):
        return type(x) in (int,float) and abs(x)<1e10 and math.isfinite(x)
    for k in ('v','t','force'):
        a=req[k]
        need(type(a) is list and len(a)%3==0 and 0<len(a)<=9000 and all(map(number,a)),'请简化网格或检查输入。')
    need(len(req['force'])==3 and 1e-5<math.hypot(*req['force'])<=1e6,'合力应在 0 至 10⁶ N 之间。')
    need(all(number(req[k]) for k in ('volume','E','nu')) and 0<req['volume'] and
         1<=req['E']<=1e6 and 0<=req['nu']<=.45,'请核对体积、弹性模量和泊松比。')
    need(type(req['refine']) is bool and type(req.get('dense',False)) is bool,'加密标记无效。')
    for f in ('fix','load'):
        need(type(req[f]) is int and 0<=req[f]<len(req['t'])//3,'请选择固定面和受力面。')
    need(all(type(i) is int and 0<=i<len(req['v'])//3 for i in req['t']),'三角形索引越界。')
    need(max(map(abs,req['v']))<=20000,'坐标超出范围。')


def norm(a):
    return np.linalg.norm(a,axis=-1)


def patches(req,*,geometry_only=False):
    validate(req)
    raw=np.array(req['v'],float).reshape(-1,3)
    x,index=np.unique(raw,axis=0,return_inverse=True)
    tri=index.reshape(-1)[np.asarray(req['t']).reshape(-1,3)]
    span=float(np.ptp(x,axis=0).max())
    need(0.1<=span<=5000 and len(np.unique(tri))==len(x),'尺寸或外表面顶点异常。')
    p,q,r=x[tri].transpose(1,0,2)
    area=np.cross(q-p,r-p)
    need(np.all(norm(area)>span**2*1e-12),'存在退化表面。')
    normals=area/norm(area)[:,None]
    volume=float(((p-x[0])*area).sum()/6)
    need(volume>0 and math.isclose(volume,req['volume'],rel_tol=1e-4),'几何体积或法向不一致。')
    owner={}
    for j,t in enumerate(tri.tolist()):
        for a,b in zip(t,t[1:]+t[:1]):
            need((a,b) not in owner,'重复或非流形面。')
            owner[a,b]=j
    graph=[set() for _ in tri]
    for (a,b),j in owner.items():
        need((b,a) in owner,'三维表面未闭合。')
        graph[j].add(owner[b,a])
    def flood(start,ok):
        group={start};pending=[start]
        while pending:
            for n in graph[pending.pop()]:
                if n not in group and ok(n):
                    group.add(n);pending.append(n)
        return group
    need(len(flood(0,lambda i:True))==len(tri),'只支持单个连通实体，不能含分离体或封闭内腔。')
    groups=[];seen=set()
    for j in range(len(tri)):
        if j in seen:continue
        group=flood(j,lambda i:i not in seen and normals[i]@normals[j]>1-1e-10 and
                    abs((x[tri[i]]-p[j])@normals[j]).max()<=1e-6*span)
        seen.update(group)
        groups.append(group)
    need(len(groups)<=512,'平面片过多，请简化曲面。')
    def locate(k):
        return next(i for i,g in enumerate(groups) if req[k] in g)
    fix,load=locate('fix'),locate('load')
    need(fix!=load or geometry_only,'不能在同一面上固定并施力。')
    loops=[]
    for group in groups:
        links={}
        for (a,b),i in owner.items():
            if i in group and owner[b,a] not in group:
                need(a not in links,'面片边界分叉。')
                links[a]=b
        rings=[]
        while links:
            start=next(iter(links));ring=[start]
            while True:
                need(ring[-1] in links,'面片回路断开。')
                nxt=links.pop(ring[-1])
                if nxt==start:break
                ring.append(nxt)
            rings.append(ring)
        def size(ids):
            a=x[ids]-x[ids[0]]
            return norm(np.cross(a,np.roll(a,-1,axis=0)).sum(axis=0))
        loops.append(sorted(rings,key=size,reverse=True))
    areas=[float(norm(area[list(g)]).sum()/2) for g in groups]
    return x,loops,fix,load,areas,span,volume


def mesh_study(req):
    """Strict geometry-only handoff. Use the same boundary validation as C3D4."""
    need(type(req) is dict and set(req)=={'type','parts'} and req['type']=='mesh-study-1'
         and type(req['parts']) is list and 1<=len(req['parts'])<=2,'网格请求无效。')
    for part in req['parts']:
        need(type(part) is dict and set(part)=={'v','t','volume'},'网格请求只接受实体边界。')
        validate(dict(**part,fix=0,load=0,force=[1,0,0],E=1,nu=0,refine=False))


def mesh(req,k,*,geometry_only=False):
    import gmsh
    x,loops,fix,load,areas,span,volume=patches(req,geometry_only=geometry_only)
    size=span/k
    m=gmsh.model
    gmsh.initialize([],readConfigFiles=False,interruptible=False)
    try:
        for name,value in [('General.Terminal',0),('General.NumThreads',1),('Mesh.MeshSizeMax',size),
                           ('Mesh.MeshSizeMin',size*.28),('Mesh.MeshSizeExtendFromBoundary',0),
                           ('Mesh.MeshSizeFromCurvature',0),('Mesh.Algorithm3D',1),('Mesh.ElementOrder',1)]:
            gmsh.option.setNumber(name,value)
        m.add('solid')
        geo=m.geo
        vertices={};lines={};faces=[]
        def segment(a,b):
            if (b,a) in lines:return -lines[b,a]
            for i in (a,b):
                if i not in vertices:vertices[i]=geo.addPoint(*x[i])
            lines[a,b]=geo.addLine(vertices[a],vertices[b])
            return lines[a,b]
        for face in loops:
            wires=[]
            for ring in face:
                wires.append(geo.addCurveLoop([segment(a,b) for a,b in zip(ring,ring[1:]+ring[:1])]))
            faces.append(geo.addPlaneSurface(wires))
        geo.addVolume([geo.addSurfaceLoop(faces)])
        geo.synchronize()
        if req['refine']:
            field=m.mesh.field
            dist=field.add('Distance')
            field.setNumbers(dist,'SurfacesList',[faces[load]])
            val=field.add('Threshold')
            for name,value in [('InField',dist),('SizeMin',size*.5),('SizeMax',size),
                               ('DistMin',span*.06),('DistMax',span*.32)]:
                field.setNumber(val,name,value)
            field.setAsBackgroundMesh(val)
        m.mesh.generate(3)
        ids,pts,_=m.mesh.getNodes()
        need(4<=len(ids)<=12000,'节点超过 12000 或无体网格，请简化模型。')
        tags=np.zeros(int(ids.max())+1,dtype=int)-1
        tags[ids]=np.arange(len(ids))
        def elements(dim,tag=-1):
            types,_,nodes=m.mesh.getElements(dim,tag)
            need(list(types)==[4 if dim==3 else 2],'网格单元类型异常。')
            return tags[nodes[0]].reshape(-1,dim+1)
        T=elements(3)
        need(1<=len(T)<=48000 and len(np.unique(T))==len(ids),'体网格过大或存在孤立节点。')
        X=pts.reshape(-1,3)
        if geometry_only:
            geometry(X,T,volume)
            return dict(X=X.tolist(),T=T.tolist())
        fixed=np.unique(elements(2,faces[fix]))
        surface=elements(2,faces[load])
        p,q,r=X[surface].transpose(1,0,2)
        a=norm(np.cross(q-p,r-p))/2
        need(math.isclose(a.sum(),areas[load],rel_tol=1e-5),'受力面积与选面不符。')
        weights=np.zeros(len(X))
        np.add.at(weights,surface,np.repeat((a/a.sum()/3)[:,None],3,axis=1))
        need(not np.intersect1d(fixed,surface).size,'固定面与加载面共用节点，请选择不相邻的面。')
        return X,T,fixed,weights,volume,areas[load]
    finally:
        gmsh.finalize()


def geometry(X,T,volume):
    A=X[T]
    d=A[:,1:]-A[:,:1]
    vols=np.linalg.det(d)/6
    L2=sum(((A[:,i]-A[:,j])**2).sum(axis=1) for i in range(4) for j in range(i))
    q=12*np.cbrt(3*vols)**2/L2
    need(np.all(vols>0) and np.min(q)>.002,'存在翻转或过度畸变单元。')
    need(math.isclose(vols.sum(),volume,rel_tol=2e-5),'体网格与原实体体积不一致。')
    a=np.linalg.inv(d).transpose(0,2,1)
    return vols,np.concatenate((-a.sum(axis=1,keepdims=True),a),axis=1),float(q.min())


def deck(req,X,T,fixed,f):
    yield '*HEADING'
    yield 'CAE solid / linear static / mm N MPa'
    yield '*NODE,NSET=ALLN'
    for i,p in enumerate(X,1):
        yield str(i)+','+','.join(f'{v:.14g}' for v in p)
    yield '*ELEMENT,TYPE=C3D4,ELSET=VOL'
    for i,t in enumerate(T,1):
        yield str(i)+','+','.join(str(v+1) for v in t)
    yield '*NSET,NSET=HOLD'
    for i in range(0,len(fixed),12):
        yield ','.join(str(v+1) for v in fixed[i:i+12])
    yield '*MATERIAL,NAME=MAT'
    yield '*ELASTIC'
    yield f"{req['E']:.12g},{req['nu']:.12g}"
    yield '*SOLID SECTION,ELSET=VOL,MATERIAL=MAT'
    yield '*BOUNDARY'
    yield 'HOLD,1,3'
    yield '*STEP'
    yield '*STATIC'
    yield '*CLOAD'
    for i,j in zip(*np.nonzero(f)):
        yield f'{i+1},{j+1},{f[i,j]:.14g}'
    yield '*NODE PRINT,NSET=ALLN'
    yield 'U'
    yield '*NODE PRINT,NSET=HOLD'
    yield 'RF'
    yield '*EL PRINT,ELSET=VOL'
    yield 'S'
    yield '*END STEP'

def read(path,nn,nt,fixed):
    header=[('displacements','ALLN',3),('forces','HOLD',3),('stresses','VOL',6)]
    data=[{}, {}, {}]
    i=-1
    for line in path.read_text('ascii').splitlines():
        row=line.split()
        if not row or (i==-1 and ''.join(row) in ('STEP1','INCREMENT1')):continue
        if 'time' in row:
            i+=1
            need(i<3 and row[0]==header[i][0] and 'for set '+header[i][1]+' and time' in line and float(row[-1])==1,'缺失或重复求解步。')
            continue
        need(i>=0 and len(row)==header[i][2]+1+(i==2),'结果列数错误。')
        node=int(row[0])-1
        if i==2:need(row[1]=='1','C3D4 积分点错误。')
        val=[float(x) for x in row[-header[i][2]:]]
        need(node not in data[i] and all(map(math.isfinite,val)),'重复标签或非有限值。')
        data[i][node]=val
    records=[]
    for d,ids in zip(data,(range(nn),fixed,range(nt))):
        need(set(d)==set(ids),'节点、反力或积分点记录缺失。')
        records.append(np.array([d[j] for j in ids]))
    return records


def verify(req,X,T,fixed,w,vols,G,U,R,S):
    # Reconstruct strain and internal nodal forces from the printed 3-D fields.
    grad=np.einsum('tei,tej->tij',U[T],G)
    strain=(grad+grad.transpose(0,2,1))/2
    E,nu=req['E'],req['nu']
    expected=E/(1+nu)*(strain+np.eye(3)*np.trace(strain,axis1=1,axis2=2)[:,None,None]*nu/(1-2*nu))
    stress=S[:,[[0,3,4],[3,1,5],[4,5,2]]]
    internal=np.zeros_like(X)
    np.add.at(internal,T,np.einsum('tij,tej,t->tei',stress,G,vols))
    f=w[:,None]*req['force']
    loads=f.copy()
    loads[fixed]+=R
    moment=np.cross(X-X.mean(axis=0),loads).sum(axis=0)
    ext=float((f*U).sum()/2)
    energy=float(np.einsum('tij,tij,t',strain,stress,vols)/2)
    scale=norm(req['force'])
    errors=dict(force=float(norm(loads.sum(axis=0))/scale),
                moment=float(norm(moment)/(np.ptp(X,axis=0).max()*scale)),
                fixed=float(abs(U[fixed]).max()),
                residual=float(norm(internal-loads).max()/scale),
                energy=abs(ext-energy)/max(abs(ext),1e-15),
                stress=float(abs(expected-stress).max()/max(abs(stress).max(),1e-15)))
    limits=dict(force=1e-6,moment=1e-6,fixed=1e-9,residual=1e-6,energy=2e-5,stress=5e-4)
    need(all(math.isfinite(q) and q<limits[k] for k,q in errors.items()) and energy>0,
         '独立复核失败，请检查原始场、约束与平衡。')
    return dict(errors=errors,energy=energy,reaction=R.sum(axis=0).tolist(),
                tip=(w@U).tolist(),strain=float(abs(strain).max()))


def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,allow_nan=False,separators=(',',':')),encoding='ascii')
    tmp.replace(path)


def compute(req,root,progress=lambda _:None):
    if isinstance(req,dict) and req.get('type')=='mesh-study-1':
        mesh_study(req)
        for i,k in enumerate(LEVELS):
            progress('Gmsh 体网格')
            folder=root/str(i)
            folder.mkdir()
            solids=[mesh(dict(**b,fix=0,load=0,force=[1,0,0],E=1,nu=0,refine=False),k,geometry_only=True)
                    for b in req['parts']]
            need(sum(len(x['X']) for x in solids)<=2500,'合计超过 2500 节点，请简化几何。')
            save(folder/'field.json',dict(level=k,meshes=solids))
            yield {'level':k}
        return
    validate(req)
    try:
        import gmsh  # noqa: F401
    except (ImportError,OSError) as ex:
        raise ValueError('工作站缺少可用的 Gmsh，请检查安装。') from ex
    cmd=calculix.solver(strict=True)
    need(cmd,'工作站未配置 CalculiX。')
    for i,k in enumerate(DENSE if req.get('dense') else LEVELS):
        folder=root/str(i)
        folder.mkdir()
        progress('Gmsh 体网格')
        X,T,b,w,V,A=mesh(req,k)
        v,G,q=geometry(X,T,V)
        f=w[:,None]*req['force']
        (folder/'solid.inp').write_text('\n'.join(deck(req,X,T,b,f))+'\n',encoding='ascii')
        progress('CalculiX 静力求解')
        calculix.run_ccx(folder,cmd,'solid')
        progress('原始场与平衡复核')
        U,R,S=read(folder/'solid.dat',len(X),len(T),b)
        meta=verify(req,X,T,b,w,v,G,U,R,S)
        save(folder/'field.json',dict(X=X.tolist(),T=T.tolist(),U=U.tolist(),S=S.tolist(),
            quality=q,volume=V,area=A,level=k,**meta))
        yield meta


def main():
    root=Path.cwd()
    def progress(phase):
        save(root/'progress.json',dict(stage=phase,level=1+len(done)))
    done=[]
    try:
        req=json.loads((root/'request.json').read_bytes())['params']
        for result in compute(req,root,progress):done.append(result)
        save(root/'finished.json',{'ok':True})
        print('SOLID_FIELDS_VERIFIED')
    except Exception as ex:
        message='工作站未完成计算，请检查几何、体网格和 CCX 日志。'
        if isinstance(ex,ValueError) and str(ex) and '\u4e00'<=str(ex)[0]<='\u9fff':
            message=str(ex)[:110]
        save(root/'finished.json',{'ok':False,'reason':message})
        raise

if __name__=='__main__':
    main()
