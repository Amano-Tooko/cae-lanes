"""Original lab geometry in mm. Parametric swept rings and line members, no user script."""
import json
import math
from sol101 import require


def sample():
    return b'{"schema":1,"radius":60,"bay":120,"collar":30,"sectors":8,"skin":1,"brace":1.5}'


def generate(raw,seed=1,root='joint',skin=None,brace=None):
    data=json.loads(raw)
    require(set(data)=={'schema','radius','bay','collar','sectors','skin','brace'} and
            all(type(v) in (int,float) and math.isfinite(v) for v in data.values()) and data['schema']==1,'geometry')
    R,H,L,N=[data[k] for k in ('radius','bay','collar','sectors')]
    t=data['skin'] if skin is None else skin
    b=data['brace'] if brace is None else brace
    require(type(t) in (int,float) and type(b) in (int,float) and .4<=t<=3 and .6<=b<=3,'section')
    require(30<=R<=100 and 60<=H<=240 and 20<=L<=60 and type(N)==int and N in (8,12,16),'dimensions')
    require(type(seed)==int and seed in (1,2,3) and root in ('joint','support'),'mesh or boundary')
    lines=['*Heading','** Orbital instrument support - N mm t s']
    def emit(*rows):lines.extend(rows)
    def ring(i):return [round(R*fun(2*math.pi*i/N),8) for fun in (math.cos,math.sin)]
    def csv(*xs):return ','.join(map(str,xs))
    def labels(j):return csv(*[1+i+N*j for i in range(N)])
    def part(title,zs):
        emit('*Part, name='+title,'*Node')
        for j,z in enumerate(zs):
            for i in range(N):emit(csv(j*N+i+1,*ring(i),z))
    part('Drum',[L*j/(seed*2) for j in range(2*seed+1)])
    emit('*Element, type=S4R, elset=Panels')
    for j in range(2*seed):
        for i in range(N):
            a=1+i+j*N
            c=1+(i+1)%N+j*N
            emit(csv(a,a,c,c+N,a+N))
    emit('*Distribution, name=Fabric, location=ELEMENT, table=Axes',',0,0,1,0,1,0')
    for j in range(2*seed):
        for i in range(N):
            x,y=ring(i)
            u,v=ring((i+1)%N)
            emit(csv(1+j*N+i,0,0,1,round(x-u,8),round(y-v,8),0))
    emit('*Orientation, name=Longitudinal, system=RECTANGULAR','Fabric','3,0.',
         '*Shell Section, elset=Panels, composite, orientation=Longitudinal, layup=Stack',
         csv(t,3,'Tape',0,'Outer'),csv(.4,3,'Film',90,'Inner'),
         '*Nonstructural Mass, elset=Panels, units=TOTAL MASS, distribution=VOLUME PROPORTIONAL',
         '0.00003','*End Part')
    part('Cage',[0,H])
    for group,delta in [('Posts',0),('Lattice',1)]:
        emit('*Element, type=B31, elset='+group)
        for j in range(1):
            for i in range(N):
                end=(i+delta*(1 if j%2==0 else -1))%N
                emit(csv(1+i+N*j+delta*N,1+i+N*j,1+end+N*(j+1)))
    emit('*Beam Section, elset=Posts, material=Alloy, section=BOX','4,4,.35,.35,.35,.35','1,0,0',
         '*Beam Section, elset=Lattice, material=Alloy, section=CIRC',str(b),'0,1,0',
         '*End Part','*Assembly, name=Bench')
    for inst,partname,z in [('Base','Drum',0),('Truss','Cage',L),('Cap','Drum',L+H)]:
        emit('*Instance, name='+inst+', part='+partname,csv(0,0,z))
        if inst=='Cap':emit('0,0,0,0,0,1,90')
        emit('*End Instance')
    emit('*Node','501,0,0,0',csv(502,0,0,H+2*L),'*Nset, nset=Mount','501','*Nset, nset=Probe','502')
    for group,inst,j in [('Seat','Base',0),('Low','Truss',0),('High','Truss',1),('EndRim','Cap',2*seed)]:
        emit('*Nset, nset='+group+', instance='+inst,labels(j))
    for group in ('Seat','Low','High','EndRim'):
        emit('*Surface, name=Face'+group+', type=NODE',group+',1.')
    for inst in ('Base','Cap'):
        emit('*Surface, name=Side'+inst+', type=ELEMENT',inst+'.Panels,SPOS')
    for edge,dest in [('Low','Base'),('High','Cap')]:
        emit('*Tie, name=Bond'+edge+', type=NODE TO SURFACE, adjust=no','Face'+edge+',Side'+dest)
    for edge,rp in [('Seat','Mount'),('EndRim','Probe')]:
        emit('*Coupling, constraint name=Join'+edge+', ref node='+rp+', surface=Face'+edge,'*Kinematic','1,6')
    emit('*End Assembly','*Distribution Table, name=Axes','COORD3D,COORD3D')
    for mat,elastic,props in [('Alloy','','70000.,0.3'),('Tape',', type=ENGINEERING CONSTANTS',
            '120000.,9000.,9000.,0.22,0.22,0.3,4500.,4500.\n3400.'),('Film',', type=LAMINA','60000.,8000.,0.22,3500.,3500.,3000.')]:
        emit('*Material, name='+mat,'*Density','2.7e-9' if mat=='Alloy' else '1.6e-9','*Elastic'+elastic,props)
    emit('*Boundary',('Low' if root=='joint' else 'Mount')+',ENCASTRE')
    for step,d in [('Side','1,0,0'),('Axial','0,0,-1')]:
        emit('*Step, name='+step,'*Static','0.5,1.','*Dload, op=NEW',',GRAV,9810.,'+d,
             '*Output, field','*Node Output','U,RF,UR,RM','*Element Output, directions=YES','S','*End Step')
    emit('*Step, name=Vibration, perturbation','*Frequency, eigensolver=LANCZOS','20,','*Output, field','*Node Output','U','*End Step')
    return ('\n'.join(lines)+'\n').encode()


def candidate(source,edits):
    from general_copy import assess
    from sol101 import digest
    require(type(edits)==dict and set(edits)=={'seed','skin','brace','root'},'geometry settings')
    require(all(type(edits[k]) in (float,int) for k in ('skin','brace')),'sections')
    original=generate(source)
    raw=generate(source,**edits)
    data=json.loads(source)
    out,view,r=assess(raw,{})
    require(raw==out,'reread')
    r.update(original=digest(source),generatedFrom=digest(original),parameters=edits,
             before=dict(seed=1,root='joint',skin=data['skin'],brace=data['brace']))
    view['info']['orbit']=r
    return raw,view,r
