"""Checks on CAE-exported diagnostic copies, never grant execution."""
import re
from collections import Counter
import numpy as np
from assembly_inventory import blocks
from general_survey import decode
from sol101 import require


def properties(raw,rows):
    text=decode(raw)[0]
    titles=iter(re.findall(r'(?im)^\*\* Section: (.+?)\s*$',text))
    scope=material=''
    inventory={}
    exact=[]
    def value(tag,name,attr,x):
        k=tag,scope,name,attr
        require(k not in inventory,'ambiguous section or property')
        inventory[k]=float(x)
    for k,a,r in blocks(text):
        if k=='PART':scope=a['NAME']
        if k=='END PART':scope=''
        if k=='MATERIAL':material=a['NAME']
        if k in ('SHELL SECTION','BEAM SECTION'):
            title=next(titles).split('  Profile:')[0].strip().upper()
            if 'COMPOSITE' in a:
                for ply in r:
                    require(len(ply)==5,'laminate row')
                    name=a['LAYUP']+'/'+ply[4]
                    value('Ply',name,'thickness',ply[0])
                    value('Angle',name,'orientationValue',ply[3])
                    exact.append((name,ply[1:3]))
            elif k=='SHELL SECTION':
                value('Shell',title,'thickness',r[0][0])
                exact.append((title,r[0][1:]))
            else:
                exact.append((title,r[1:]))
                if a['SECTION']=='BOX':
                    require(len(r[0])==6 and len(set(r[0][2:]))==1,'nonuniform wall')
                    value('Beam',title,'t1',r[0][2])
                    exact.append((title,r[0][:2]))
                else:
                    require(a['SECTION']=='CIRC' and len(r[0])==1,'profile')
                    value('Beam',title,'r',r[0][0])
        elif k=='NONSTRUCTURAL MASS':
            candidates=[x for x in rows if x['tag']=='NSM' and x['part'].upper()==scope]
            require(len(candidates)==1 and len(r)==1,'ambiguous NSM')
            value('NSM',candidates[0]['name'].upper(),'magnitude',r[0][0])
        elif k=='ELASTIC':
            value('Material',material,'E1',r[0][0])
            exact.append((material,r[0][1:],r[1:]))
    expected={(x['tag'],x['part'].upper(),x['name'].upper(),x['attr']):x['value'] for x in rows if x['tag']!='Mesh'}
    require(expected.keys()==inventory.keys(),'property coverage')
    for k,v in inventory.items():
        require(np.isclose(v,expected[k],rtol=5.01e-6,atol=1e-12),'CAE printed property mismatch')
    return exact,inventory


def projection(points,tri):
    # Triangle projection onto the faceted midsurface. No automatic tolerance or tie adjustment.
    a,b,c=np.moveaxis(np.asarray(tri,float),1,0)
    u,v=b-a,c-a
    n=np.cross(u,v)
    det=(n*n).sum(1)
    require(len(det)>0 and np.all(det>1e-18) and len(det)*len(points)<=5000000,'projection scope')
    result=[]
    for p in points:
        r=p-a
        s=(np.cross(r,v)*n).sum(1)/det
        t=(np.cross(u,r)*n).sum(1)/det
        ok=(s>=-1e-7)&(t>=-1e-7)&(s+t<=1+1e-7)
        gap=(r*n).sum(1)/np.sqrt(det)
        if ok.any():
            d=np.min(abs(gap[ok]))
            result.append(float(d))
    return dict(total=len(points),outside=len(points)-len(result),maxGap=max(result) if result else None)


def audit(raw,view,groups):
    info=view['info']
    objs={o['name']:o for o in view['objects']}
    surfaces={(s['scope'],s['name']):s for s in info['surfaces']}
    def cloud(ref):
        surf=surfaces['',ref]
        require(surf['type']=='NODE','expected node surface')
        xyz=[]
        for row in surf['members']:
            owner,_,local=row[0].partition('.')
            if local:
                o=objs[owner]
                ids=set(o['sets'][local])
                hits=[x for i,x in zip(o['labels'],o['xyz']) if i in ids]
                require(len(hits)==len(ids)>0,'missing nodes')
                xyz.extend(hits)
            else:
                rp,=info['referencePoints'][owner]
                xyz.append(rp['assemblyPosition'])
        x=np.array(xyz,float)
        require(x.ndim==2 and x.shape[1]==3 and np.isfinite(x).all(),'unresolved node cloud')
        return x
    checks=[]
    for tie in info['ties']:
        points=cloud(tie['secondary'])
        owner,_,local=tie['main'].partition('.')
        if not local:
            other=cloud(owner)
            require(len(other)==len(points)==1,'unsupported point tie')
            checks.append(dict(total=1,outside=0,maxGap=float(np.linalg.norm(points-other))))
            continue
        o=objs[owner]
        f=surfaces[o['part'],local]
        tri=[]
        byid={e:ids for e,j,ids in o['faces']}
        for k,side in f['members']:
            require(side in ('SNEG','SPOS'),'face side')
            for e in groups[o['part'],'ELSET',k,'']:
                x=[o['xyz'][i] for i in byid[e]]
                require(len(x) in (3,4),'shell face')
                tri.append(x[:3])
                if len(x)==4:tri.append([x[0],x[2],x[3]])
        checks.append(projection(points,tri))
    scope=''
    cover=Counter()
    for k,a,r in blocks(decode(raw)[0]):
        if k=='PART':scope=a['NAME']
        elif k=='END PART':scope=''
        elif k in ('SHELL SECTION','BEAM SECTION'):
            for e in groups[scope,'ELSET',a['ELSET'],'']:
                cover[scope,e]+=1
    expected={(o['part'],e) for o in objs.values() for e,j,ids in o['faces']}
    require(cover.keys()==expected and max(cover.values())==1,'missing or repeated sections')
    return checks
