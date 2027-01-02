"""Offline-only remesh comparison for partitioned planar laminates. No task API."""
from collections import defaultdict
import numpy as np
from sol101 import require


def coordinate_frame(values):
    """Keep the two input vectors unchanged in the deck. Normalize for audit only."""
    a,b=np.asarray(values,dtype=float).reshape(2,3)
    z=np.cross(a,b)
    require(np.isfinite(z).all() and np.linalg.norm(z)>1.e-10,'invalid local basis')
    z=z/np.linalg.norm(z)
    x=a/np.linalg.norm(a)
    return np.array([x,np.cross(z,x),z])


def transfer(old, new, axes, normal):
    """Audit centroid ownership and corner coverage on one planar geometric face.

    A centroid on an interface cannot select an orientation. An element spanning
    two distinct fields is a diagnostic interpolation, never an equivalence proof.
    """
    require(old and new and set(old)==set(axes),'orientation coverage')
    n=np.asarray(normal,float)
    require(abs(np.linalg.norm(n)-1)<1.e-6,'face normal')
    for row in set(map(tuple,axes.values())):
        require(abs(coordinate_frame(row)[2]@n)>.99999,'basis not in reference plane')
    groups=defaultdict(list)
    for e in old:
        groups[tuple(axes[e])].append(e)
    if len(groups)==1:
        return {i:next(iter(groups)) for i in new},[]
    # Compare exact overlap in the local plane. Vertices outside every source
    # cell (e.g. a remeshed curved rim) are not extrapolated silently.
    first=coordinate_frame(next(iter(groups)))
    offset=np.asarray(next(iter(old.values()))[0])
    def polygon(x):
        xyz=(np.asarray(x)-offset)@first.T
        require(np.max(abs(xyz[:,2]))<.001,'nonplanar orientation patch')
        poly=xyz[:,:2].copy()
        if signed_area(poly)<0:poly=poly[::-1]
        require(len(poly) in (3,4) and all(side(a,b,c)>0 for a,b,c in zip(
            poly,np.roll(poly,-1,axis=0),np.roll(poly,-2,axis=0))),'invalid element polygon')
        return poly
    polys={e:polygon(coords) for e,coords in old.items()}
    result={}
    flags=[]
    for i,x in new.items():
        p=polygon(x)
        center=p.mean(axis=0)
        area=signed_area(p)
        choices=set()
        areas=defaultdict(float)
        for j,t in polys.items():
            if (p.max(0)<t.min(0)).any() or (t.max(0)<p.min(0)).any():continue
            key=tuple(axes[j])
            # Treat round-off at an interface as ambiguity, not a tie-break.
            eps=64*np.finfo(float).eps*max(1.,float(np.max(abs(t))))**2
            if all(side(a,b,center)>=-eps for a,b in zip(t,np.roll(t,-1,axis=0))):choices.add(key)
            value=intersection(p,t)
            if value>0:areas[key]+=value
        require(len(choices)==1,'missing or ambiguous centroid owner')
        result[i]=next(iter(choices))
        delta=area-sum(areas.values())
        if len(areas)!=1 or abs(delta)>1.e-9*area:
            flags.append(dict(element=i,areas=[(list(k),v) for k,v in areas.items()],
                              area=area,uncovered=delta))
    return result,flags


def side(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])


def signed_area(poly):
    return sum(side(poly[0],poly[j],poly[j+1]) for j in range(1,len(poly)-1))/2.


def intersection(p,t):
    poly=list(p)
    for a,b in zip(t,np.roll(t,-1,axis=0)):
        if len(poly)<3:return 0.
        old,poly=poly,[]
        for u,v in zip(old,old[1:]+old[:1]):
            l,r=side(a,b,u),side(a,b,v)
            if l>=0:poly.append(u)
            if (l>=0)!=(r>=0):poly.append(u+(v-u)*(l/(l-r)))
    return abs(signed_area(poly))


def sections(cards,groups,part):
    """Recover element ownership without relying on section names or row order."""
    scope=None
    lookup={}
    for k,a,r in cards:
        if k=='PART':scope=a['NAME']
        if k=='END PART':scope=None
        if scope==part and k in ('BEAM SECTION','SHELL SECTION'):
            for i in groups[scope,'ELSET',a['ELSET'],'']:
                require(i not in lookup,'overlapping section assignments')
                lookup[i]=(k,a,r)
    return lookup


def unique_section(lookup,elements):
    require(elements and all(i in lookup for i in elements),'missing section')
    row=lookup[elements[0]]
    require(all(lookup[i]==row for i in elements),'mixed section region')
    return row


def material_table(cards):
    result={}
    for i,(k,opt,_) in enumerate(cards):
        if k!='MATERIAL':continue
        name=opt['NAME']
        require(name not in result,'duplicate material')
        density,elastic=cards[i+1:i+3]
        require(density[0]=='DENSITY' and not density[1] and elastic[0]=='ELASTIC','material model')
        kind=elastic[1].get('TYPE','ISOTROPIC')
        names={'ISOTROPIC':'E nu','LAMINA':'E1 E2 nu12 G12 G13 G23',
               'ENGINEERING CONSTANTS':'E1 E2 E3 nu12 nu13 nu23 G12 G13 G23'}[kind]
        ((rho,),)=density[2]
        values=[float(z) for row in elastic[2] for z in row]
        require(len(values)==len(names.split()),'elastic data length')
        result[name]=dict(zip(names.split(),values),density=float(rho)*1e12)
    return result



def distributed_axes(study,meshes,directions):
    """Build an offline comparison deck. Do not register it as an approved study."""
    from deck28 import generate,audit,_nums
    raw=generate(study,meshes)
    audit(raw,study,meshes)
    expected={(x['id'],i) for x in study['items'] for i,s in enumerate(x['attrs']) if 'plies' in s and 'axis' in s}
    require(set(directions)==expected,'incomplete direction field')
    text=raw.decode('ascii')
    tables=[]
    for name,j in sorted(directions):
        ids=meshes[name]['regions'][j]
        field=directions[name,j]
        require(set(ids)==set(field),'direction member mismatch')
        start=text.index('*Part, name=P'+name+'\n')
        end=text.index('*End Part',start)
        ref='*Orientation, name=DIR%d, system=RECTANGULAR\n'%j
        pos=text.index(ref,start,end)
        tail=text.index('\n',pos+len(ref),end)
        tag='AX%sR%d'%(name,j)
        rows=['*Distribution, name='+tag+', location=ELEMENT, table=T'+tag,', 1.,0.,0.,0.,1.,0.']
        for e in sorted(ids):
            vals=field[e]
            coordinate_frame(vals)
            rows.append(_nums([e]+list(vals)))
        tables.extend(['*Distribution Table, name=T'+tag,'COORD3D, COORD3D'])
        text=text[:pos]+'\n'.join(rows)+'\n'+ref+tag+text[tail:]
    return (text+'\n'.join(tables)+'\n').encode('ascii')

def rebuild_regions(item,g,mesh,old,mp,expected_part,cards,groups,masses):
    """Diagnostic overlay only. Supply a verified one-to-one, local part mapping.

    The input must be a reviewed, internally generated CAE export. The output
    never grants approval or changes the saved phone draft.
    """
    from assembly28 import check_mesh,check_props,reinforce,with_ribs
    if not __debug__:raise RuntimeError('offline assertions required')
    name=item['id']
    require(not item.get('attrs') and not item.get('ribs') and 'mass' not in item,'blank region study required')
    require(g['kind']=='shell' and g['counts']==[0,0],'unmeshed shell part required')
    for key in ('points','edges','faces'):
        require(sorted(mp[key])==list(range(len(g[key]))),'geometry mapping drift')
    require(len(old['faces'])==len(g['faces']) and len(old['beamids'])==len(g['edges']),'topology drift')
    x=dict(item,attrs=[])
    directions,details,old_new={},[],{}
    mat=material_table(cards)
    part=old['name']
    require(part==expected_part,'part correspondence')
    source=sections(cards,groups,part)

    wires=[mp['edges'][k] for k,ids in enumerate(old['beamids']) if ids]
    ribs=[e for e in wires if e not in g.get('wires',[])]
    if ribs:x['ribs']=ribs
    m=dict(reinforce(g,x,mesh),kind='shell')
    assert check_mesh(with_ribs(g,x),m)>0
    coords={n:q for n,*q in m['nodes']}
    conn={e:ns for e,*ns in m['elements']}
    nodes={n:q for n,*q in old['coords']}
    oldcells={}
    distributions={}
    orientation={}
    scope=None
    for k,o,r in cards:
        if k=='PART':scope=o['NAME']
        if k=='END PART':scope=None
        if scope!=part:continue
        if k=='ELEMENT':
            require(o.get('TYPE') in ('S4R','S3','B31'),'unsupported element')
            oldcells.update({int(e):list(map(int,ns)) for e,*ns in r})
        if k=='DISTRIBUTION':
            require(len({row[0] for row in r[1:]})==len(r)-1,'duplicate direction label')
            assert o['LOCATION']=='ELEMENT'
            distributions[o['NAME']]={int(e):tuple(map(float,vals)) for e,*vals in r[1:]}
        if k=='ORIENTATION':
            assert o['SYSTEM']=='RECTANGULAR' and r[1]==['3','0.']
            orientation[o['NAME']]=r[0][0]
    assert source.keys()==oldcells.keys()
    used=set()
    def region(oldids,idx):
        assert not used.intersection(oldids)
        used.update(oldids)
        old_new[name,idx]=oldids
        return unique_section(source,oldids)
    for z in range(len(g['faces'])):
        oldface=old['faces'][mp['faces'].index(z)]
        ids=oldface['ids']
        k,opt,rows=region(ids,z)
        assert k=='SHELL SECTION'
        if 'COMPOSITE' not in opt:
            assert rows[0][1]=='5'
            prop=dict(mat[opt['MATERIAL']],thickness=float(rows[0][0]))
        else:
            dist=distributions[orientation[opt['ORIENTATION']]]
            newids=m['regions'][z]
            axes={e:dist[e] for e in ids}
            assigned,flags=transfer({e:[nodes[n] for n in oldcells[e]] for e in ids},
              {e:[coords[n] for n in conn[e]] for e in newids},axes,g['faces'][z]['normal'])
            details.append(dict(instance=name,face=z,old=axes,new=assigned,flags=flags))
            directions[name,z]=assigned
            axis=coordinate_frame(next(iter(assigned.values())))[0].tolist()
            prop=dict(axis=axis,plies=[])
            for thick,num,material,angle,ply in rows:
                assert num=='3'
                prop['plies'].append(dict(mat[material],thickness=float(thick),angle=float(angle)))
        x['attrs'].append(prop)
    for ix,e in enumerate(m.get('wires',[])):
        edge=mp['edges'].index(e)
        k,opt,rows=region(old['beamids'][edge],len(g['faces'])+ix)
        assert k=='BEAM SECTION' and len(rows)==2
        dim=list(map(float,rows[0]))
        axis=list(map(float,rows[1]))
        ref,=[s['axis'] for s in old['beams'] if edge in s['edges']]
        assert np.allclose(axis,ref,atol=1e-7,rtol=1.e-6)
        section=dict(mat[opt['MATERIAL']],axis=axis)
        if opt['SECTION']=='BOX':section['box']=dim
        else:
            assert opt['SECTION']=='CIRC'
            section['radius'],=dim
        x['attrs'].append(section)
    assert used==set(oldcells)
    for ns in masses:
        if ns['part']!=part:continue
        assert 'mass' not in x and ns['attributes']['UNITS']=='TOTAL MASS' and ns['attributes']['DISTRIBUTION']=='VOLUME PROPORTIONAL'
        selected=set(groups[part,'ELSET',ns['attributes']['ELSET'],''])
        faces=[z for z in range(len(g['faces'])) if set(old_new[name,z])<=selected]
        assert {e for z in faces for e in old_new[name,z]}==selected
        x['mass']=dict(kg=float(ns['rows'][0][0])*1000,faces=faces)
    for z,prop in enumerate(x['attrs']):check_props(with_ribs(g,x),z,prop)

    return x,m,directions,details,old_new
