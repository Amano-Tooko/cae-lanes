"""Review-only topology and output demand. No job creation."""
import numpy as np
import deck28
import four26
import mechanics22
import static29
import review21
from native_review09 import key
from sol101 import require

def inspect(state,mesh,doc):
    s=state['diagnosticCopy']['settings']
    current=static29.inspect_review(doc,mesh,state,s)
    require(all(state['diagnosticCopy'][k]==v for k,v in current.items()),'stale review')
    report=review21.report(state)
    groups,hits=static29.review_regions(state,s)
    d,ms=state['draft'],state['meshes']
    regions={}
    beam_locations={}
    totals={}
    for item in d['items']:
        name=item['id']
        m=ms[name]
        nodes={i:np.array(xyz,float) for i,*xyz in m['nodes']}
        cells={e:ids for e,*ids in m['elements']}
        for i,(reg,a) in enumerate(zip(m['regions'],item['attrs'])):
            pts=four26.points(a)
            beam=four26.family(a) in ('box','circle')
            kinds={}
            directions=[]
            for e in reg:
                ns=cells.pop(e)
                kind={2:'B31',3:'S3',4:'S4R'}[len(ns)]
                require(beam==(kind=='B31'),'wrong section')
                kinds.setdefault(kind,[]).append(e)
                p=np.array([nodes[j] for j in ns])
                if beam:
                    axis=np.array(a['axis'])
                    tangent=p[1]-p[0]
                    require(np.linalg.norm(tangent)>0,'zero length')
                    tangent/=np.linalg.norm(tangent)
                    first=axis-tangent*(axis@tangent)
                    normal=np.cross(tangent,first)
                else:
                    normal=np.cross(p[1]-p[-1],p[2]-p[0])
                    require(np.linalg.norm(normal)>0,'zero area')
                    normal/=np.linalg.norm(normal)
                    if 'discrete' in a:
                        frame=np.array(m['frames'][str(e)])
                        require(np.dot(np.cross(frame[:3],frame[3:]),normal)>.9999,'frame reversal')
                        axis=frame[:3]
                    elif 'axis' in a:axis=np.array(a['axis'])
                    else:axis=np.eye(3)[1 if abs(normal[0])>.9999 else 0]
                    first=axis-normal*(normal@axis)
                require(np.linalg.norm(first)>1e-8,'degenerate orientation')
                directions.append([e,*(first/np.linalg.norm(first)),*(normal/np.linalg.norm(normal))])
            for kind,ids in kinds.items():
                tag=f'{kind}@{name}.R{i}'
                totals[kind]=totals.get(kind,0)+len(ids)
                regions[tag]=dict(points=pts,count=len(ids),members=key(sorted(ids)),axes=key(directions))
            if beam:beam_locations[name]=m['kind']
        require(not cells,'unassigned elements')
    ties=[]
    for tie in d['ties']:
        a=tie['master'][0]
        master=sorted({e for i in deck28.main_faces(tie,ms[a]) for e in ms[a]['regions'][i]})
        slave=sorted(deck28._members(ms,tie['slave'],('edge','point')))
        ties.append([a,len(master),key(master),tie['slave'][0],len(slave),key(slave)])
    loads=mechanics22.evaluate(state,groups,s['steps'])
    sections=sum(v['count']*len(v['points']) for v in regions.values())
    opts={k:dict(rows=report['nodes']*(6+s['modes'])+n*sections,
                 series=3*(6+s['modes'])+n*sum(len(v['points']) for v in regions.values()))
          for k,n in [('S',2),('S+E',4)]}
    return dict(report=report,topology=totals,locations=beam_locations,ties=ties,
                pairs=deck28.point_pairs(d['couplings']),costs=opts,regions=regions,
                loads=loads,requested='S',eligible=False)
