from general import inspect
from general_geometry import DEFAULT

def example(project,solid=False,kind='tie'):
    entry=next(x for x in project.draft['library'] if x['name']==('Prism.step' if solid else 'Bridge.inp'))
    items=[dict(id='I'+str(i+1),source=x['source'],pose=[int(n) if n==int(n) else n for n in x['pose']],seed=5 if solid else 0,
                scale=1,props=DEFAULT.copy(),overrides={}) for i,x in enumerate(entry['items'])]
    if solid:
        items.append(dict(items[0],id='I2',pose=[20,*items[0]['pose'][1:]]))
    state=dict(items=items,rows=[],steps=1)
    bs,_,_=inspect(project.catalog,state)
    def row(t,a,b='',v=0):
        return dict(type=t,a=a,b=b,value=v,axis=1 if solid else 3,step=0,active=True,frame='global',
                    refs=[bs[s.split(':')[0]].ref for s in (a,b) if s],rp=[0,0,0])
    x='X' if solid else 'Z'
    state['rows']=[row('fix','I1:'+x+'-'),row(kind,'I2:'+x+'-','I1:'+x+'+'),row('pressure' if solid else 'force','I2:'+x+'+',v=-10 if solid else 1000)]
    return state


def specimen(root):
    root.mkdir()
    (root/'base.inp').write_text("""*Part,name=Wall
*Node
1,0,-5,-5
2,0,5,-5
3,0,5,5
4,0,-5,5
*Element,type=S4R
1,1,2,3,4
*Nset,nset=Edge
1,2
*End Part
""")
    beam=['*Part,name=Arm','*Node']
    beam.extend('%d,%d,0,0'%(i+1,i*2) for i in range(31))
    beam+=['*Element,type=B31']
    beam.extend('%d,%d,%d'%(i,i,i+1) for i in range(1,31))
    beam+=['*Nset,nset=Root','1','*Nset,nset=Tip','31','*End Part']
    (root/'stem.inp').write_text('\n'.join(beam)+'\n')


def setup(cat,kind):
    items=[dict(id='I'+str(i+1),source=d['items'][0]['source'],pose=list(d['items'][0]['pose']),
                scale=1,seed=0,props=DEFAULT.copy(),overrides={}) for i,d in enumerate(cat.entries)]
    a,b=[cat.describe(x) for x in items]
    def row(t,k,v=0,axis=2):
        pair=t in ('weld','pin')
        return dict(type=t,a=k,b='I1:E1.S1' if pair else '',value=v,axis=axis,step=0,active=True,
                    refs=[b.ref,a.ref] if pair else [a.ref if k.startswith('I1:') else b.ref],
                    rp=[0,0,0],frame='global')
    rows=[row('fix','I1:ALL'),row(kind,'I2:SET_ROOT'),row('force','I2:SET_TIP',-1)]
    if kind=='pin':
        rows.extend(row('ur','I2:SET_TIP',axis=i) for i in range(1,4))
    return dict(items=items,rows=rows,steps=1)
