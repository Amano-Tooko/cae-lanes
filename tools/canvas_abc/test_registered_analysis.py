"""Synthetic only. A fork with two separate outboard panels and shared mount."""
import re
import unittest
from general_series import build
from general_survey import report
from registered_analysis import describe, edit_links
from assembly_copy import loads, apply_edits


def fork():
    raw=build(nx=7,m=6).decode()
    raw=raw.replace('West','Spine').replace('East','BranchA').replace('Panel','SkinModule')
    raw=raw.replace('*Node\n900,','*Instance, name=ReturnWing, part=SkinModule\n42,10,0\n*End Instance\n*Node\n900,')
    raw=raw.replace('*Surface, name=SlaveEdge','*Nset, nset=Back, instance=ReturnWing\n1,2,3\n'
                    '*Surface, name=Rear, type=NODE\nBack,1.\n*Surface, name=SlaveEdge')
    raw=raw.replace('*Tie, name=Bond, adjust=no','*Tie, name=BackJoint, adjust=yes\nRear,RootSkin\n*Tie, name=Bond, adjust=yes')
    raw=raw.replace('*Kinematic\n1,6\n','*Kinematic\n')
    raw=re.sub(r'\*Cload\nDrive,1,[^\n]+','*Dload, op=NEW\n,GRAV,9810,0.,0.,-1.',raw)
    raw=raw.replace('Load1','Service').replace('Load2','Transport')
    raw=raw.replace('*Step, name=Modes','*Step, name=Lift\n*Static\n1,1\n*Dload, op=NEW\n,GRAV,500,0.,1.,0.\n'
                    '*Output, field, variable=PRESELECT\n*End Step\n*Step, name=Bands')
    return raw.encode()


class Profile(unittest.TestCase):
    def spec(self,r):
        return describe(r,report(r)['info'])

    def test_inventory(self):
        raw=fork()
        spec=self.spec(raw)
        self.assertEqual(len(report(raw)['objects']),3)
        self.assertEqual([x['name'] for x in spec['steps']],['SERVICE','TRANSPORT','LIFT','BANDS'])
        self.assertEqual(spec['steps'][-1]['modes'],6)
        self.assertEqual(spec['adjust'],[True,True])
        self.assertEqual(edit_links(raw,spec),raw)

    def test_independent(self):
        raw=fork()
        s=dict(clamp=True,trim=False,adjust=[True,False],kinematic=[False],sections={},gravity=loads(raw))
        s['gravity'][2]=[1000,1,0,0]
        v=apply_edits(raw,s,[])
        parsed=self.spec(v)
        self.assertEqual(parsed['adjust'],s['adjust'])
        self.assertEqual(parsed['kinematic'],[False])
        self.assertEqual(loads(v)[:2],loads(raw)[:2])
        self.assertEqual(parsed['steps'][2]['gravity'],s['gravity'][2])
        self.assertIn(b'BackJoint, adjust=yes',v)

    def test_fail_closed(self):
        r=fork()
        for raw in [r+b'*Include, input=file\n',r.replace(b'GRAV',b'P1'),r.replace(b'Back,1.',b'NotThere,1.'),
                    r.replace(b'ref node=Drive',b'ref node=Missing'),r.replace(b'Kinematic',b'Distributing'),
                    r.replace(b'9810',b'NaN'),r.replace(b'Lift',b'Service')]:
            with self.subTest(case=len(raw)),self.assertRaises(ValueError):self.spec(raw)
        with self.assertRaises(ValueError):edit_links(r,dict(adjust=[True],kinematic=[True]))


# Imported mesh and printed-property fixtures, no MDB and no solver.
MESH=b"""*Heading
*Part, name=Top
*Node
31,0,0,0
32,8,0,0
35,8,5,0
38,0,5,0
*Element,type=S4R
28,31,32,35,38
*Elset,elset=Upper
28
*Surface,type=ELEMENT,name=Outside
Upper,SPOS
** Section: Cover
*Shell Section,elset=Upper,material=Alloy
1.25,5
*End Part
*Part,name=Leg
*Node
101,0,0,0
120,0,0,4
132,0,0,9
*Element,type=B31
89,101,120
92,120,132
*Elset,elset=Rib
89,92
*Nset,nset=Foot
101
*Nset,nset=Nose
132
** Section: Rod
*Beam Section,elset=Rib,material=Alloy,section=CIRC
0.2
1,0,0
*End Part
*Assembly,name=Frame
*Instance,name=Deck,part=Top
*End Instance
*Instance,name=Post,part=Leg
5,2,0
*End Instance
*Node
447,5,2,9
*Nset,nset=Driver
447
*Nset,nset=Hinge,instance=Deck
31,38
*Surface,type=NODE,name=Point
Post.Foot,1.
*Surface,type=NODE,name=End
Post.Nose,1.
*Tie,name=PointJoint,adjust=YES
Point,Deck.Outside
*Coupling,constraint name=Guide,ref node=Driver,surface=End
*Kinematic
*End Assembly
*Material,name=Alloy
*Density
2.7E-9
*Elastic
70000,0.3
*Boundary
Hinge,ENCASTRE
*Step,name=Shipping
*Static
0.1,1.
*Dload
,GRAV,9810.,0.,0.,-1.
*Output,field,variable=PRESELECT
*End Step
*Step,name=FreeVibration,perturbation
*Frequency,eigensolver=Lanczos
3,
*Output,field,variable=PRESELECT
*End Step
"""
def fixture(root):
    from types import SimpleNamespace
    from native_review09 import write,key
    from sol101 import digest
    from assembly_copy import AssemblyCopy
    base=root/'base'
    base.mkdir()
    folder=root/'editor'
    folder.mkdir()
    edges=[dict(part='Leg',length=9,ids=[89,92])]
    rows=[dict(tag=t,kind='property',part=p,name=n,attr=a,value=x) for t,p,n,a,x in (
        ('Shell','Top','Cover','thickness',1.25),('Beam','Leg','Rod','r',.2),('Material','','Alloy','E1',70000))]
    (base/'Review.inp').write_bytes(MESH)
    write(base/'after.json',rows)
    write(folder/'edges.json',edges)
    write(folder/'source.json',dict(native=key(rows),inp=digest(MESH),edges=key(edges)))
    return AssemblyCopy(SimpleNamespace(root=root,base=base,rev=key(rows),rows=rows,check=lambda:None))


class RegisteredEditor(unittest.TestCase):
    def test_two_unrelated_parts_one_static(self):
        import tempfile
        from pathlib import Path
        from native_review09 import key
        from registered_analysis import candidate
        with tempfile.TemporaryDirectory() as tmp:
            session=fixture(Path(tmp))
            def rpc(task,value):
                return session.page('phone',dict(native=session.rev,editor=key(session.inputs),task=task,value=value))
            for i in range(2):
                rpc('add',i)
                rpc('create',i)
            rpc('position',[0,0])
            state=dict(session.defaults,sections={'1':[.21,'ALLOY']},gravity=[[8000,1,0,0]])
            record=rpc('draft',state)
            self.assertFalse(record['eligible'])
            pin=record['proof']
            req=dict(native=session.rev,proof=pin)
            with self.assertRaises(ValueError):candidate(session,'unbound',req,pin)
            raw,view,spec=candidate(session,'phone',req,pin)
            self.assertIn(b'0.21',raw)
            self.assertEqual(spec['steps'][0]['name'],'SHIPPING')
            self.assertEqual(spec['steps'][0]['gravity'],[8000,1,0,0])
            self.assertEqual(spec['steps'][-1]['modes'],3)
            rpc('draft',session.defaults)
            with self.assertRaises(ValueError):candidate(session,'phone',req,pin)
