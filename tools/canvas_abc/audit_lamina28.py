"""Read-only CAE reimport comparison. Never invokes a launcher or solver."""
from pathlib import Path
from copy import deepcopy
from math import radians, cos, sin
import numpy as np
import sys


def near(actual,expected):
    assert np.allclose(actual,expected,rtol=2e-6,atol=1e-11),(actual,expected)


def transformed_modulus(row,degrees):
    """Plane-stress transformed reduced stiffness Qbar11, not a structural result."""
    e1,e2,nu,g12,_,_=row
    d=1-nu*nu*e2/e1
    m,n=cos(radians(degrees)),sin(radians(degrees))
    return (e1*m**4+e2*n**4+2*nu*e2*m*m*n*n)/d+4*g12*m*m*n*n


def check_orientation_field(blocks,expected):
    found={}
    for ids,values in blocks:
        assert len(values)==6*len(ids)
        for i,label in enumerate(ids):
            assert label not in found
            found[label]=tuple(values[6*i:6*i+6])
    assert found=={label:tuple(values) for label,values in expected.items()}


def compare(draft,meshes,meta,directions=None):
    from deck28 import _world
    ids=set(meshes)
    assert set(meta['instances'])==ids
    materials=set()
    def material(name,s):
        model,constants,density=meta['props'][name]
        materials.add(name)
        near(density,[[s['density']*1e-12]])
        if 'E3' in s:
            assert model=='ENGINEERING_CONSTANTS'
            near(constants,[[s[k] for k in ('E1','E2','E3','nu12','nu13','nu23','G12','G13','G23')]])
            return [constants[0][i] for i in (0,1,3,6,7,8)]
        if 'E1' in s:
            assert model=='LAMINA'
            near(constants,[[s[k] for k in ('E1','E2','nu12','G12','G13','G23')]])
        else:
            assert model=='ISOTROPIC'
            near(constants,[[s['E'],s['nu']]])
        return constants[0]

    for item in draft['items']:
        name=item['id']
        mesh=meshes[name]
        xyz=_world(item,mesh)
        actual={i:p for i,*p in meta['positions'][name]}
        assert xyz.keys()==actual.keys()
        for i,x in xyz.items():
            assert np.max(np.abs(actual[i]-x))<1e-5
        assignment=meta['assign']['P'+name]
        masses=assignment.get('masses',[])
        if 'mass' in item:
            mass,=masses
            assert mass['distribution']=='VOLUME_PROPORTIONAL' and mass['units']=='TOTAL_MASS'
            assert not mass['suppressed']
            near(mass['tonnes'],item['mass']['kg']/1000.)
            assert sorted(mass['elements'])==sorted(e for j in item['mass']['faces'] for e in mesh['regions'][j])
        else:
            assert not masses
        assert len(assignment['regions'])==len(item['attrs'])
        for idx,s in enumerate(item['attrs']):
            labels=sorted(mesh['regions'][idx])
            region,=[a for a in assignment['regions'] if sorted(a['elements'])==labels]
            rows=region['section']
            if 'plies' in s:
                ori,=[a for a in assignment['orientations'] if sorted(a['labels'])==labels]
                if directions is None:
                    near(ori['first'],s['axis'])
                else:
                    assert ori['type']=='FIELD'
                    expected=directions[name,idx]
                    assert sorted(expected)==labels
                    check_orientation_field(meta['fields'][ori['field']],expected)
                assert ori['angle']==0 and ori['axis']=='AXIS_3'
                assert len(rows)==len(s['plies'])
                for layer,(mat,t,angle) in zip(s['plies'],rows):
                    vals=material(mat,layer)
                    near([t,angle],[layer['thickness'],layer['angle']])
                    print(name,idx,mat,t,angle,'Qbar11 MPa',round(transformed_modulus(vals,angle),4))
            else:
                material(rows[0],s)
                near(rows[1],s.get('box',s.get('radius',s.get('thickness'))))
                if 'radius' in s or 'box' in s:
                    beam,=[a for a in assignment['beams'] if sorted(a['labels'])==labels]
                    near(beam['axis'],s['axis'])
    assert materials==set(meta['materials'])
    def membership(label,ref):
        ident,kind,j=ref
        assert sorted(meta['sets'][label])==sorted([ident,n] for n in meshes[ident]['mapping'][kind][j])
    from deck28 import point_pairs
    pairs=point_pairs(draft['couplings'])
    assert len(meta['constraints'])==len(draft['ties'])+len(draft['couplings'])+len(pairs)
    for j,i in pairs:
        link=meta['constraintsInfo']['PAIR%d-1'%i]
        assert "'AT%d'"%j in link and "'AT%d'"%i in link and "'adjust': ON" in link
    for i,tie in enumerate(draft['ties'],1):
        membership('SECONDARY'+str(i),tie['slave'])
        ident,_,j=tie['master']
        assert sorted(meta['surfaces']['MAIN'+str(i)])==sorted([ident,n] for f in tie.get('faces',[j]) for n in meshes[ident]['regions'][f])
        link=meta['constraintsInfo']['BOND%d-1'%i]
        assert "'MAIN%d'"%i in link and "'SECONDARY%d'"%i in link and ("'adjust': ON" if tie.get('adjust') else "'adjust': OFF") in link
    for i,c in enumerate(draft['couplings'],1):
        if 'radius' in c:
            instance=c['region'][0]
            expected=sorted([instance,n] for n,*x in meta['positions'][instance]
                            if np.linalg.norm(np.asarray(x)-c['rp'])<c['radius'])
            assert expected and sorted(meta['sets']['TARGET'+str(i)])==expected
        else:
            membership('TARGET'+str(i),c['region'])
        if 'control' in c:
            membership('RP'+str(i),c['control'])
        else:
            near(meta['rp']['RP'+str(i)],[c['rp']])
        link=meta['constraintsInfo']['LINK%d'%i]
        assert "'controlPoint': ('RP%d'"%i in link and "'surface': ('TARGET%d'"%i in link
        for dof,field in enumerate(['u1','u2','u3','ur1','ur2','ur3'],1):
            assert "'%s': %s"%(field,'ON' if dof in c['dofs'] else 'OFF') in link


def negative_checks(draft, meshes, meta):
    from deck28 import generate
    from contextlib import redirect_stdout
    from io import StringIO
    for mistake in ('offset', 'wrong edge', 'wrong member', 'wrong stiffness'):
        d, m = deepcopy(draft), deepcopy(meta)
        if mistake == 'offset':
            d['items'][2]['t'][0] -= .01
        elif mistake == 'wrong edge':
            d['ties'][0]['slave'][2] = 0
        elif mistake == 'wrong member':
            members = m['sets']['SECONDARY1']
            inst = members[0][0]
            members[0] = next([inst,row[0]] for row in m['positions'][inst]
                              if [inst,row[0]] not in members)
        else:
            next(row for row in m['props'].values() if row[0]=='LAMINA')[1][0][0] *= .9
        try:
            with redirect_stdout(StringIO()):
                if mistake in ('offset','wrong edge'):
                    generate(d,meshes)
                else:
                    compare(d,meshes,m)
        except (ValueError,AssertionError) as exc:
            print('rejected',mistake,str(exc)[:60])
        else:
            raise AssertionError(mistake)


def verify(root):
    from assembly28 import read, Workspace, fingerprint
    ws=Workspace(root/'R/demo')
    assert not list(ws.pending())
    for folder,m in ws.files.values():
        assert fingerprint(root/'test'/m['label'])==m['source']
    cases=[]
    for receipt in sorted(ws.root.glob('*/*/done.json')):
        folder=receipt.parent
        req=read(folder/'request.json')
        ws.current(req['owner'])
        data=ws.readback(folder,req,read(receipt))
        p=root/'imports'/folder.parent.name[:8]/folder.name
        assert fingerprint(p/'Assembly.inp')==data['proof']
        assert 'Node-based surfaces' in (p/'abaqus.rpy').read_bytes().decode('latin1')
        print(folder.name,data['audit'])
        compare(req['draft'],data['meshes'],read(p/'round.json'))
        cases.append((req['draft'],data))
    assert len(cases)==2
    coarse, fine = [deepcopy(case[0]) for case in cases]
    for a,b in zip(coarse['items'],fine['items']):
        assert not a['local'] and b['local']
        b['local'] = []
    assert coarse==fine
    for field in ('nodes','elements','tieNodes','coupledNodes'):
        assert cases[0][1]['audit'][field]<cases[1][1]['audit'][field]
    negative_checks(req['draft'],data['meshes'],read(p/'round.json'))
    print('PASS native reimports',len(cases))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    root=Path(sys.argv[1]).resolve()
    pc=root/'R/CAE-Pocket'
    sys.path[:0]=[str(pc/'tools/canvas_abc'),str(pc)]
    verify(root)
