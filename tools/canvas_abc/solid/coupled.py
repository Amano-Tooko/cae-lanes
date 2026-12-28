"""Registered solid. Client controls face IDs and physics, never paths or CCX syntax."""
from contextlib import contextmanager
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .volume import need, save, calculix
else:
    from volume import need, save, calculix


def check(p,model):
    need(model and type(p) is dict and set(p)=={
        'type','key','fix','move','axis','delta','rp','E','nu','nonlinear','holes','grip','size'
    } and p['type']=='coupled-v1' and p['key']==model['key'],'模型不匹配，请重新载入工作站模型。')
    def real(x):
        return type(x) in (int,float) and abs(x)<1.e7 and math.isfinite(x)
    for k in ('fix','move'):
        group=p[k]
        need(type(group) is list and 0<len(group)<=16 and
             all(type(i) is int and str(i) in model['faces'] for i in group) and
             len(set(group))==len(group),'请检查面组。')
    need(set(p['fix']).isdisjoint(p['move']),'同一个面不能同时固定和耦合。')
    need(type(p['axis']) is int and 0<=p['axis']<=2 and real(p['delta']) and
         1.e-6<=abs(p['delta'])<=max(model['mm'])*.05,'位移应非零，且不超过模型最大尺寸的 5%。')
    need(type(p['rp']) is list and len(p['rp'])==3 and all(map(real,p['rp'])) and
         math.dist(p['rp'],model['center'])<=3*max(model['mm']),'参考点坐标超出范围。')
    need(real(p['E']) and 1<=p['E']<=1e6 and real(p['nu']) and 0<=p['nu']<=.45,'请检查材料。')
    need(all(type(p[k]) is bool for k in ('nonlinear','holes','grip')) and
         real(p['size']) and p['size'] in model['sizes'],'网格或非线性参数无效。')


@contextmanager
def geometry(c,h):
    import gmsh
    source=Path(c['source'])
    need(sha256(source.read_bytes()).hexdigest()==c['sha256'],'已登记的源文件发生变化，请重新配对。')
    gmsh.initialize([],readConfigFiles=False,interruptible=False)
    try:
        for name,value in [('General.Terminal',0),('General.NumThreads',1),('Mesh.MaxNumThreads3D',1),
                           ('Mesh.MeshSizeExtendFromBoundary',0),('Mesh.MeshSizeFromPoints',0),
                           ('Mesh.MeshSizeFromCurvature',0),('Mesh.MeshSizeMax',h),('Mesh.MeshSizeMin',c['floor'])]:
            gmsh.option.setNumber(name,value)
        g=gmsh.model
        g.add('body')
        o=g.occ
        parts=o.importShapes(str(source))
        need(len(parts)==1 and parts[0][0]==3,'仅支持一个三维实体。')
        cuts=[(1,o.addLine(o.addPoint(*a),o.addPoint(*b))) for a,b in c['splits']]
        if cuts:o.fragment(parts,cuts)
        o.synchronize()
        bodies=g.getEntities(3)
        need(len(bodies)==1,'分面必须保留单一实体。')
        entities=g.getEntities(2)
        faces={str(i):dict(area=o.getMass(2,i),center=list(o.getCenterOfMass(2,i)),
                           bounds=list(g.getBoundingBox(2,i)),kind=g.getType(2,i)) for _,i in entities}
        identity=dict(volume=o.getMass(*bodies[0]),faces=faces,config=c,gmsh=gmsh.__version__)
        key=sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
        yield g,faces,identity['volume'],key
    finally:
        gmsh.finalize()


def prepare(path):
    c=json.loads(Path(path).read_bytes())
    c['source']=str((Path(path).parent/c['source']).resolve())
    with geometry(c,max(c['sizes'])) as (g,faces,V,key):
        m=g.mesh
        m.generate(2)
        node,xyz,_=m.getNodes()
        X=xyz.reshape(-1,3)
        index=np.full(int(node.max())+1,-1,int)
        index[node]=np.arange(len(node))
        T=[]; owner=[]
        for tag in faces:
            types,_,nodes=m.getElements(2,int(tag))
            need(list(types)==[2],'预览只支持三角形表面。')
            T.extend(index[nodes[0]].tolist())
            owner.extend([int(tag)]*(len(nodes[0])//3))
        need(len(T)<=180000 and min(T)>=0,'预览网格过大或无效。')
        box=np.asarray(g.getBoundingBox(*g.getEntities(3)[0])).reshape(2,3)
        preset=dict(c['preset'],type='coupled-v1',key=key)
        model=dict(key=key,sha256=c['sha256'],volume=V,faces=faces,center=box.mean(0).tolist(),
                   mm=np.ptp(box,axis=0).tolist(),fine=c['fine'],local=c['local'],sizes=c['sizes'],preset=preset,
                   v=X.round(8).ravel().tolist(),t=T,owner=owner)
        check(preset,model)
        for k,expected in c.get('areas',{}).items():
            need(math.isclose(sum(faces[str(i)]['area'] for i in preset[k]),expected,rel_tol=1e-6),
                 '面组面积与登记值不符。')
        return dict(config=c,model=model)


def background(field,c,p):
    h=p['size']
    fields=[]
    def add(kind,**options):
        i=field.add(kind)
        for k,v in options.items():field.setNumber(i,k,v)
        return i
    if c['walls']:
        dist=add('Distance')
        field.setNumbers(dist,'SurfacesList',c['walls'])
        fields.append(add('Threshold',InField=dist,SizeMin=h*c['ratio'],SizeMax=h,
                          DistMin=c['near'],DistMax=c['far']))
        if p['holes']:
            fields.append(add('Threshold',InField=dist,SizeMin=c['fine'],SizeMax=h,
                              DistMin=c['inner'],DistMax=c['outer']))
    if p['grip']:
        for a,b in c['boxes']:
            fields.append(add('Box',VIn=c['local'],VOut=h,XMin=a[0],XMax=b[0],YMin=a[1],YMax=b[1],
                              ZMin=a[2],ZMax=b[2],Thickness=c['blend']))
    if fields:
        group=add('Min')
        field.setNumbers(group,'FieldsList',fields)
        field.setAsBackgroundMesh(group)


def mesh(c,p):
    with geometry(c,p['size']) as (g,faces,V,key):
        need(p['key']==key,'分面已改变，请重新载入。')
        m=g.mesh
        background(m.field,c,p)
        m.generate(3)
        need(len(m.getElements(3)[1][0])<=85000,'体网格超过当前工作站限额。')
        m.setOrder(2)
        if min(m.getElementQualities(m.getElements(3)[1][0],'minSICN'))<.06:
            m.optimize('HighOrder')
        node,xyz,_=m.getNodes()
        X=xyz.reshape(-1,3)
        need(len(X)<=150000,'二次网格节点数超过限额。')
        index=np.full(int(node.max())+1,-1,int)
        index[node]=np.arange(len(node))
        types,ids,nodes=m.getElements(3)
        need(list(types)==[11],'需为二次四面体。')
        ref=m.getElementProperties(11)[4].reshape(-1,3)
        order=list(range(4))
        for a,b in [(0,1),(1,2),(0,2),(0,3),(1,3),(2,3)]:
            order.append(int(np.flatnonzero(np.linalg.norm(ref-.5*(ref[a]+ref[b]),axis=1)<1e-10)[0]))
        T=index[nodes[0]].reshape(-1,10)[:,order]
        det=m.getElementQualities(ids[0],'minDetJac')
        q=m.getElementQualities(ids[0],'minSICN')
        need(sorted(order)==list(range(10)) and T.min()==0 and len(np.unique(T))==len(X)
             and np.min(det)>0 and np.min(q)>0,'存在反转或退化单元，停止求解。')
        def nodeset(k):
            return np.unique(np.concatenate([index[m.getNodes(2,i,includeBoundary=True)[0]] for i in p[k]]))
        lo,hi=nodeset('fix'),nodeset('move')
        need(not np.intersect1d(lo,hi).size,'两组面共享节点，请重选不相邻的面。')
        return dict(X=X,T=T,lo=lo,hi=hi,quality=q,minJac=np.min(det))

def deck(p,q):
    X,T=q['X'],q['T']
    yield '*HEADING'
    yield 'Registered solid / N mm MPa'
    yield '*NODE,NSET=SOLIDN'
    for i,x in enumerate(X,1):
        yield str(i)+','+','.join(f'{v:.13g}' for v in x)
    rp=len(X)+1
    yield '*NODE,NSET=REF'
    yield str(rp)+','+','.join(map(str,p['rp']))
    yield '*NODE,NSET=ROT'
    yield f'{rp+1},0.,0.,0.'
    yield '*ELEMENT,TYPE=C3D10,ELSET=VOL'
    for i,t in enumerate(T,1):
        yield str(i)+','+','.join(map(str,t+1))
    for name,s in [('HOLD',q['lo']),('MOVE',q['hi'])]:
        yield '*NSET,NSET='+name
        for i in range(0,len(s),12):yield ','.join(map(str,s[i:i+12]+1))
    yield '*MATERIAL,NAME=MAT'
    yield '*ELASTIC'
    yield f"{p['E']},{p['nu']}"
    yield '*SOLID SECTION,ELSET=VOL,MATERIAL=MAT'
    yield f'*RIGID BODY,NSET=MOVE,REF NODE={rp},ROT NODE={rp+1}'
    yield '*BOUNDARY'
    yield 'HOLD,1,3'
    yield '*STEP,NLGEOM,INC=30' if p['nonlinear'] else '*STEP'
    yield '*STATIC'
    yield '1.,1.,1.e-5,1.'
    yield '*BOUNDARY'
    dof=p['axis']+1
    yield f"{rp},{dof},{dof},{p['delta']}"
    for name,what in [('HOLD','RF'),('MOVE','RF'),('REF','U,RF'),('ROT','U'),('SOLIDN','U')]:
        yield '*NODE PRINT,NSET='+name+',FREQUENCY=100'
        yield what
    yield '*EL PRINT,ELSET=VOL,FREQUENCY=100'
    yield 'S'
    yield '*END STEP'


def verify(folder,q,p):
    from scipy.spatial.transform import Rotation
    X,T,lo,hi=[q[s] for s in ['X','T','lo','hi']]
    need('Job finished' in (folder/'solver.log').read_text(errors='ignore'),'未检测到完整求解。')
    lines=(folder/'solid.dat').read_text('ascii').splitlines()
    heads=[i for i,row in enumerate(lines) if 'for set' in row]
    names=['HOLD','MOVE','REF','REF','ROT','SOLIDN','VOL']
    kinds=['forces','forces','displacements','forces','displacements','displacements','stresses']
    need(len(heads)==len(names),'输出段缺失或重复。')
    tables=[]
    for a,b,key,kind in zip(heads,heads[1:]+[len(lines)],names,kinds):
        need('for set '+key+' and time' in lines[a] and lines[a].strip().startswith(kind)
             and float(lines[a].split()[-1])==1,'输出段或最终载荷步不完整。')
        table=np.loadtxt(lines[a+1:b],ndmin=2)
        need(table.shape[1]==(8 if key=='VOL' else 4) and np.isfinite(table).all(),'原始场缺列或非有限。')
        tables.append(table)
    R,F,u,r,rot,disp,S=tables
    for tab,ids in zip(tables,[lo,hi,[len(X)],[len(X)],[len(X)+1],np.arange(len(X))]):
        need(np.array_equal(np.sort(tab[:,0]),np.asarray(ids)+1),'节点缺失或编号不符。')
    need(np.array_equal(S[:,0],np.repeat(np.arange(1,len(T)+1),4)) and
         np.array_equal(S[:,1],np.tile([1,2,3,4],len(T))),'积分点缺失或编号不符。')
    U=disp[np.argsort(disp[:,0]),1:]
    ref=u[0,1:]
    a=p['axis']
    force=r[0,1+a]
    hold=R[:,1:].sum(0)
    move=F[:,1:].sum(0)
    need(np.max(abs(U[lo]))<1.e-9 and abs(ref[a]-p['delta'])<=max(1.e-10,abs(p['delta'])*1.e-6),
         '固定端或位移加载不符。')
    dx=X[hi]-p['rp']
    angle=rot[0,1:]
    turn=Rotation.from_rotvec(angle).apply(dx)-dx if p['nonlinear'] else np.cross(angle,dx)
    err=np.max(abs(U[hi]-ref-turn))
    need(err<1.e-5,'参考点与面组刚性运动不符。')
    need(force*p['delta']>0,'轴向反力与位移不一致。')
    balance=np.linalg.norm(hold+move)/abs(force)
    need(balance<1.e-6 and abs(force+hold[a])/abs(force)<2.e-6,'面组或参考点反力不平衡。')
    stats=dict(R=force,fixed=hold[a],refU=ref.tolist(),rotation=angle.tolist(),rigiderr=err,balance=balance,
               quality=q['quality'].min(),minJac=q['minJac'],nodes=len(X),elements=len(T),grips=[len(lo),len(hi)])
    return U,S[:,2:].reshape(-1,4,6),stats


def surface(q,U,S,stats,p):
    X,T=q['X'],q['T']
    # Opposed faces share three corners. Keep mid-edge nodes on exterior facets.
    faces={}
    for i,t in enumerate(T.tolist()):
        for row in ((0,1,2,4,5,6),(0,1,3,4,8,7),(1,2,3,5,9,8),(2,0,3,6,7,9)):
            nodes=[t[j] for j in row]
            key=tuple(sorted(nodes[:3]))
            if key in faces:del faces[key]
            else:faces[key]=(nodes,i)
    tri=[];owners=[]
    for (a,b,c,d,e,f),index in faces.values():
        tri.extend([[a,d,f],[d,b,e],[f,e,c],[d,e,f]])
        owners.extend([index]*4)
    node,idx=np.unique(tri,return_inverse=True)
    elem,owner=np.unique(owners,return_inverse=True)
    a,b,c,d,e,f=np.moveaxis(S,-1,0)
    vm=np.sqrt(.5*((a-b)**2+(a-c)**2+(b-c)**2)+3*(d*d+e*e+f*f))
    i,j=np.unravel_index(vm.argmax(),vm.shape)
    stats.update(peak=vm[i,j],peakEl=int(i)+1,peakIP=int(j)+1,
                 peakCenter=X[T[i,:4]].mean(0).tolist(),umax=np.linalg.norm(U,axis=1).max())
    means=np.column_stack([vm.mean(1),S[:,:,p['axis']].mean(1),vm.max(1)])
    return dict(params=p,stats=stats,X=X[node].round(8).ravel().tolist(),U=U[node].ravel().tolist(),
                T=idx.ravel().tolist(),owner=owner.ravel().tolist(),node=(node+1).tolist(),
                element=(elem+1).tolist(),S=means[elem].round(7).ravel().tolist())


def main():
    root=Path.cwd()
    def progress(phase):
        save(root/'progress.json',dict(stage=phase,level=1))
    try:
        p=json.loads((root/'request.json').read_bytes())['params']
        config=json.loads((root/'registered.json').read_bytes())
        check(p,config['model'])
        cmd=calculix.solver(strict=True)
        need(cmd,'工作站未配置 CalculiX。')
        folder=root/'0'
        folder.mkdir()
        progress('Gmsh 分面与二次网格')
        q=mesh(config['config'],p)
        np.savez(folder/'mesh.npz',**q)
        (folder/'solid.inp').write_text('\n'.join(deck(p,q))+'\n',encoding='ascii')
        progress('CalculiX · '+str(len(q['T']))+' 个 C3D10')
        calculix.run_ccx(folder,cmd,'solid')
        progress('核查加载、耦合和反力')
        U,S,stats=verify(folder,q,p)
        save(folder/'field.json',surface(q,U,S,stats,p))
        save(root/'finished.json',dict(ok=True))
    except Exception as ex:
        reason='工作站未完成，检查几何、网格、收敛与计算日志。'
        if isinstance(ex,ValueError) and str(ex) and '\u4e00'<=str(ex)[0]<='\u9fff':
            reason=str(ex)[:110]
        save(root/'finished.json',dict(ok=False,reason=reason))
        raise


if __name__=='__main__':
    main()
