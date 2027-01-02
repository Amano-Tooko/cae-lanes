"""Exercise exports only, no solver, APK, server or authorization required."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from assembly_inventory import blocks
from condition_studio import Study
from general import Project
from sol101 import digest

HERE=Path(__file__).resolve().parent
SAMPLE=HERE.parents[1]/'examples/pocket-workstation/FinBlank.inp'


def project(folder):
    desk=SimpleNamespace(engines={'abaqus':Path('abq2022.bat')},jobs={})
    return Project(desk,folder)


def example(view):
    def region(instance,kind,ids):
        return dict(instance=instance,mesh=view['refs'][instance],kind=kind,ids=ids)
    rail=region('LEAF','nodeSet','part/RAIL')
    skin=region('LEAF','faceSet','part/SKIN')
    return dict(steps=['Pull','Press'],points=[dict(name='Hub',xyz=[20,15,32])],rows=[
        dict(kind='tie',name='Root',main=skin,secondary=region('POLE','node',[2]),side='SPOS',adjust=False),
        dict(kind='couple',name='Head',anchor=dict(rp='HUB'),region=region('POLE','edge',[[122,0]]),dofs=[1,2,3,6]),
        dict(kind='fix',name='Seat',region=rail,step=1,dofs=[1,2,3,4,5,6]),
        dict(kind='force',name='Tip',region=dict(rp='HUB'),step=1,xyz=[0,0,5]),
        dict(kind='fix',name='Hold',region=region('LEAF','edge',[[38,0]]),step=2,dofs=[1,2,3,4,5,6]),
        dict(kind='pressure',name='Wind',region=region('LEAF','face',[33,36]),step=2,value=-.27),
        dict(kind='move',name='Travel',region=region('LEAF','node',[12]),step=2,dofs=[2],value=.07),
        dict(kind='gravity',name='Body',step=2,value=9810,xyz=[0,-1,0])])


class StudyTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.file=self.root/'thing.inp'
        self.file.write_bytes(SAMPLE.read_bytes())
        self.p=project(self.root)
        self.src=dict(deck=next(iter(self.p.catalog.decks)))
        self.view=self.rpc('open')
        self.s=example(self.view)

    def rpc(self,action='preview',device='a',**fields):
        if action!='open':
            fields=dict(revision=self.view['revision'],state=self.s)|fields
        payload=dict(op='survey',geometry=self.p.geometry,source=dict(conditions=dict(action=action,source=self.src,**fields)))
        return self.p.page(device,payload)

    def test_blank_export(self):
        self.assertFalse(any(self.view['removed'].values()))
        self.assertFalse(self.view['points'])
        v=self.rpc()
        self.assertFalse(v['eligible'])
        self.assertFalse((self.root/'condition-copies').exists())
        receipt=self.rpc('export',expected=v['proof'])
        raw=(self.root/'condition-copies'/receipt['exported']).read_bytes()
        self.assertEqual(self.file.read_bytes(),SAMPLE.read_bytes())
        self.assertEqual(receipt['proof'],digest(raw))
        cards=blocks(raw.decode())
        self.assertEqual([r for k,a,r in cards if k=='KINEMATIC'],[[['1','1'],['2','2'],['3','3'],['6','6']]])
        self.assertEqual([r for k,a,r in cards if k=='CLOAD'],[[['CPX19R4','3','5']],[]])
        self.assertEqual([r for k,a,r in cards if k=='DLOAD'],[[['CPX19R6','P','-0.27'],['GRAV','9810','0','-1','0']]])
        self.assertEqual([r for k,a,r in cards if k=='TIE'],[[['CPX19R1BS','CPX19R1AS']]])
        self.assertEqual([r for k,a,r in cards if k=='ELSET' and a['ELSET']=='CPX19R6'],[[['33','36']]])
        self.assertEqual(self.rpc('export',expected=v['proof']),receipt)
        self.assertNotIn('jobId',receipt)

    def test_reject_wrong_proof_owner_and_stale_input(self):
        v=self.rpc()
        self.assertIn('error',self.rpc(device='other'))
        self.assertIn('error',self.rpc('export',expected='x'*64))
        self.s['rows'][5]['value']=4
        self.assertIn('error',self.rpc('export',expected=v['proof']))
        self.assertNotEqual(self.rpc()['proof'],v['proof'])
        self.file.write_bytes(self.file.read_bytes()+b'\n')
        self.assertIn('error',self.rpc())

    def test_reject_empty_unsupported_and_drift(self):
        rows=self.s['rows']
        for j,updates in [(0,dict(main=dict(rows[0]['main'],instance='POLE'))),
                (0,dict(secondary=dict(rows[0]['secondary'],ids=[11]))),
                (1,dict(anchor=dict(rp='MISSING'))),(1,dict(dofs=[2,2])),
                (2,dict(region=dict(rows[2]['region'],mesh='old'))),
                (3,dict(xyz=[0,0,0])),(4,dict(region=dict(rows[4]['region'],ids=[]))),
                (5,dict(region=dict(rows[5]['region'],ids=[-2]))),(6,dict(dofs=[7])),
                (7,dict(xyz=[0,0,2])),(7,dict(name='Test\n*Include')),(7,dict(step=4)),(0,dict(kind='unknown'))]:
            with self.subTest(j=j,updates=updates):
                s=deepcopy(self.s)
                s['rows'][j].update(updates)
                self.assertIn('error',self.rpc(state=s))
        self.assertIn('error',self.rpc('submit'))
        for extra in (b'*Equation\n2\n',b'*Include,input=unknown\n',b'*Contact\n',b'*Step\n'):
            with self.assertRaises(ValueError):Study(self.file.read_bytes()+extra)

    def test_conflict_by_step_and_component(self):
        rows=self.s['rows']
        r=dict(rows[6],region=dict(rows[1]['region']),dofs=[1])
        rows[6]=r
        self.assertEqual(self.rpc()['error'],'conflict')
        r['dofs']=[5]
        self.assertIn('proof',self.rpc())
        r.update(region=rows[0]['secondary'])
        self.assertEqual(self.rpc()['conflicts'][0]['first'],'ROOT')
        r.update(region=rows[4]['region'])
        self.assertEqual(self.rpc()['error'],'conflict')
        r.update(region=dict(rows[6]['region'],kind='node',ids=[12]))
        rows.append(dict(r,name='Separate',step=1))
        self.assertIn('proof',self.rpc())
        rows.append(dict(r,name='Repeat'))
        self.assertEqual(self.rpc()['error'],'conflict')

    def test_cycle_and_implicit_sets(self):
        raw=SAMPLE.read_bytes().replace(b'*Node',b'*Node, nset=Cloud',1).replace(
            b'*Element,type=S3',b'*Element,type=S3,elset=Outside')
        d=Study(raw)
        self.assertEqual(d.groups['LEAF','node','part/CLOUD'],[3,12,17,27,46])
        self.assertEqual(d.groups['LEAF','face','part/OUTSIDE'],[10,33,36,38])
        self.s['points']+=[dict(name=t,xyz=[1,2,3]) for t in ('A','B')]
        for src,dst in [('A','B'),('B','A')]:
            self.s['rows'].append(dict(kind='tie',name='Loop'+src,side='POINT',adjust=False,
                                       main=dict(rp=src),secondary=dict(rp=dst)))
        self.assertEqual(self.rpc()['error'],'cycle')

    def test_another_mesh_names_and_instances(self):
        # Use a single quad in two different locations, shared part sets and reused node labels.
        raw=b"""*Heading
Two patches
*Part, name=Foil
*Node, nset=Line
41,0,0,0
43,6,0,0
42,6,4,0
46,0,4,0
*Element, type=S4R, elset=Body
92,41,43,42,46
*Shell Section, elset=Body, material=Al
0.2,5
*End Part
*Assembly, name=Wing
*Instance, name=PORT-A, part=Foil
*End Instance
*Instance, name=STAR-B, part=Foil
6,0,0
*End Instance
*Nset, nset=Joint, instance=PORT-A
43,42
*Nset, nset=Joint, instance=STAR-B
41,46
*End Assembly
*Material,name=Al
*Elastic
71000,0.33
"""
        self.file.write_bytes(raw)
        self.p=project(self.root)
        self.src=dict(deck=next(iter(self.p.catalog.decks)))
        self.view=self.rpc('open')
        def sel(n,kind,ids):
            return dict(instance=n,kind=kind,ids=ids,mesh=self.view['refs'][n])
        left,right='PORT-A','STAR-B'
        self.assertIn([left,'node','instance/JOINT',[42,43]],self.view['sets'])
        self.assertIn([right,'node','instance/JOINT',[41,46]],self.view['sets'])
        self.s=dict(steps=['Slide'],points=[],rows=[
            dict(kind='fix',name='Clamp',step=1,region=sel(left,'node',[41,46]),dofs=[1,2,3,4,5,6]),
            dict(kind='tie',name='Opposing',main=sel(left,'face',[92]),
                 secondary=sel(right,'nodeSet','instance/JOINT'),side='SNEG',adjust=False),
            dict(kind='pressure',name='Patch',step=1,region=sel(right,'faceSet','part/BODY'),value=-.35)])
        r=self.rpc()
        self.assertIn('proof',r)
        receipt=self.rpc('export',expected=r['proof'])
        deck=(self.root/'condition-copies'/receipt['exported']).read_bytes()
        self.assertIn(b'CPX19R2B, instance=STAR-B\n41, 46\n',deck)
        self.s['rows'][0]['region']=sel(right,'node',[41,46])
        self.assertEqual(self.rpc()['error'],'conflict')

    def test_reject_readback_drift(self):
        from condition_readback import verify
        from unittest.mock import patch
        def tamper(raw,*rest):
            bad=raw.replace(b'CPX19R6, P, -0.27',b'CPX19R6, P, -0.26')
            self.assertNotEqual(raw,bad)
            return verify(bad,*rest)
        with patch('condition_readback.verify',side_effect=tamper):
            self.assertEqual(self.rpc()['error'],'readback analysis')

    def test_native_entry(self):
        from test_registered_analysis import fixture
        from native_review09 import key
        (self.root/'fixture').mkdir()
        self.p.review=session=fixture(self.root/'fixture')
        def apply(op,val):
            return session.page('a',dict(native=session.rev,editor=key(session.inputs),task=op,value=val))
        for i in range(2):
            apply('add',i);apply('create',i)
        apply('position',[0,0])
        record=apply('draft',session.defaults)
        self.src=dict(native=session.rev)
        v=self.rpc('open')
        self.assertEqual(v['removed']['STEP'],2)
        self.assertEqual(v['removed']['TIE'],1)
        self.assertIn('error',self.rpc('open',device='b'))
        self.assertEqual(record['proof'],digest(session.raw))
        self.view=v
        self.s=dict(steps=['One'],points=[],rows=[
            dict(name='Base',kind='fix',step=1,dofs=[1,2,3],region=dict(instance='POST',mesh=v['refs']['POST'],kind='node',ids=[101])),
            dict(name='Top',kind='force',step=1,xyz=[0,2,0],region=dict(instance='POST',mesh=v['refs']['POST'],kind='node',ids=[132]))])
        self.assertIn('proof',self.rpc())
        apply('draft',dict(session.defaults,gravity=[[8000,1,0,0]]))
        self.assertIn('error',self.rpc())


if __name__=='__main__':unittest.main()
