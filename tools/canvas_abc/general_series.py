"""Closed grammar: two translated reinforced strips, explicit orientation and two axial steps."""
import re
from sol101 import require

def build(t='1.0',ply='0.5',mass='0.000001',f='1200',g='-600',nx=4,dx=6,w=10,m=20):
    length=nx*dx
    nodes='\n'.join('%d, %d, %s, 0'%(3*i+j+1,i*dx,str(j*w/2)) for i in range(nx+1) for j in range(3))
    skins='\n'.join('%d,%d,%d,%d,%d'%(2*i+j,a,a+3,a+4,a+1) for i in range(nx) for j in (1,2) for a in [3*i+j])
    rails='\n'.join('%d,%d,%d'%(100+a,a,a+3) for i in range(nx) for a in (3*i+1,3*i+3))
    edge='%d,%d,%d'%(3*nx+1,3*nx+2,3*nx+3)
    body=f"""*Heading
** mm N t s
*Part, name=Panel
*Node
{nodes}
*Element, type=S4R, elset=Skin
{skins}
*Element, type=B31, elset=Rails
{rails}
*Distribution, name=Axes, location=ELEMENT, table=FrameTable
,1.,0.,0.,0.,1.,0.
1,0.,1.,0.,-1.,0.,0.
*Orientation, name=Frame, system=RECTANGULAR
Axes
3, 0.
*Shell Section, elset=Skin, composite, orientation=Frame
  {t}, 3, Sheet, 0., PlyA
  {ply}, 3, Sheet, 90., PlyB
*Beam Section, elset=Rails, material=Steel, section=RECT
1, 1
0,0,1
*Nonstructural Mass, elset=Skin, units=TOTAL MASS, distribution=VOLUME PROPORTIONAL
{mass}
*End Part
*Assembly, name=Span
*Instance, name=West, part=Panel
*End Instance
*Instance, name=East, part=Panel
{length},0,0
*End Instance
*Node
900,{2*length},{w/2},0
*Nset, nset=Drive
900
*Nset, nset=Base, instance=West
1,2,3
*Nset, nset=Joint, instance=East
1,2,3
*Nset, nset=Tip, instance=East
{edge}
*Surface, name=SlaveEdge, type=NODE
Joint,1.
*Surface, name=RootSkin, type=ELEMENT
West.Skin,SPOS
*Surface, name=EndEdge, type=NODE
Tip,1.
*Tie, name=Bond, adjust=no, type=NODE TO SURFACE
SlaveEdge,RootSkin
*Coupling, constraint name=Grip, ref node=Drive, surface=EndEdge
*Kinematic
1,6
*End Assembly
*Distribution Table, name=FrameTable
COORD3D,COORD3D
*Material, name=Steel
*Density
7.8e-9
*Elastic
200000.,0.
*Material, name=Sheet
*Density
7.8e-9
*Elastic, type=LAMINA
200000.,200000.,0.,100000.,100000.,100000.
*Boundary
Base, ENCASTRE
"""
    for i,load in enumerate((f,g),1):
        body+=f"""*Step, name=Load{i}
*Static
0.5,1.
*Cload
Drive,1,{load}
*Output, field
*Node Output
U,RF,UR,RM
*End Step
"""
    return (body+f"""*Step, name=Modes, perturbation
*Frequency, eigensolver=LANCZOS
{m},
*Output, field
*Node Output
U
*End Step
""").encode()


from series_graph import validate_series

def check_results(folder,view,o,logs):
    import numpy as np
    from sol101 import digest
    spec=view['series']
    mass=re.findall(r'TOTAL MASS OF MODEL\s+([0-9.E+-]+)',logs)
    require(len(mass)==1 and abs(float(mass[0])/spec['mass']-1)<1e-5,'mass')
    o['massTonnes']=float(mass[0])
    rows=logs.split('(CYCLES/TIME)')[-1].strip().splitlines()[:20]
    require(len(rows)==20 and len(o['modal'])==20,'mode count')
    modes=dict(o.pop('modal'))
    require(sorted(modes)==list(range(1,21)),'mode numbers')
    freq=[]
    n=sum(len(o['labels']) for o in view['objects'])
    left,right=zip(*spec['pairs'])
    for i in range(22):
        data=(folder/('u%d.bin'%i)).read_bytes()
        u=np.frombuffer(data,'<f4').reshape(n,3)
        peak=float(np.max(np.abs(u)))
        require(np.isfinite(u).all() and peak>0 and np.max(np.abs(u[spec['fixed']]))<peak*1e-5 and
                np.max(np.abs(u[list(left)]-u[list(right)]))<peak*1e-5,'connection')
        if i<2:
            r=o['results'][i]
            force=r['net'][0]

            r['momentError']=float(np.linalg.norm(np.array(r['originMoment'])+np.cross(spec['position'],r['net'])))
            r['forceOK']=r['balance']
            r['balance']=r['forceOK'] and r['momentError']<.01
            if not spec.get('space'):
                expected=force*spec['compliance']
                r['reference']=expected
                r['relativeError']=abs(r['tip'][0]/expected-1)
                r['balance']=bool(r['balance'] and r['relativeError']<1e-5 and
                                  np.max(abs(u[spec['tip'],0]/expected-1))<1e-5)
        else:
            m=i-1
            cols=rows[m-1].split()
            hz=modes[m]
            require(len(cols)>=4 and int(cols[0])==m and np.isfinite(hz) and hz>0 and
                    (not freq or hz>=freq[-1]) and abs(float(cols[3])/hz-1)<6e-5,'frequency')
            freq.append(hz)
            view['hashes'].append(digest(data))
    view['modes']=o['modes']=freq
