from unittest import TestCase
from test_deck28 import sample
from condition_studio import Study,assembly_links
from deck28 import generate,audit


class LinkCheck(TestCase):
    def setUp(self):
        self.d,self.m=sample()

    def preview(self):
        d,m=self.d,self.m
        raw=generate(d,m)
        audit(raw,d,m)
        s=Study(generate(d,m,base_only=True))
        s.midsurface=True
        rows,points=assembly_links(s,d)
        state=dict(steps=['Load'],points=points,rows=rows)
        state['rows'].append(dict(kind='gravity',name='G',step=1,value=9810,xyz=[0,0,-1]))
        base=dict(rp='RP1') if points else dict(instance='I8',mesh=s.revs['I8'],kind='node',ids=[4])
        rows.append(dict(kind='fix',name='Base',step=1,region=base,dofs=[1,2,3,4,5,6]))
        return s.build(state)

    def test_two_faces(self):
        t=self.d['ties'][0]
        t.update(faces=[0,1],side='SNEG',adjust=True)
        raw,report=self.preview()
        self.assertIn(b'adjust=YES',raw)
        self.assertIn(b'SNEG',raw)
        for bad in [[0,0],[1],[0,2]]:
            t['faces']=bad
            with self.assertRaises(ValueError):generate(self.d,self.m)

    def test_ball(self):
        self.d['ties']=[]
        c=dict(rp=[3,7,4],radius=7.,dofs=[1,2,3,4,5,6],region=['I43','sphere',0],control=['I8','point',0])
        self.d['couplings']=[c]
        raw,report=self.preview()
        self.assertIn(b'BALL1',raw)
        for bad in [dict(radius=3.5),dict(radius=3.),dict(control=['I8','point',1]),dict(rp=[3,7,4.1])]:
            with self.assertRaises(ValueError):generate(dict(self.d,couplings=[dict(c,**bad)]),self.m)

    def test_paired(self):
        self.d['ties']=[]
        c=dict(rp=[3,7,4],radius=7.,dofs=[1,2,3,4,5,6],region=['I43','sphere',0])
        link=dict(region=['I8','edge',0],rp=c['rp'],dofs=c['dofs'],join=True)
        self.d['couplings']=[c,link]
        raw,report=self.preview()
        self.assertIn(b'adjust=YES',raw)
        for bad in [dict(rp=[3,7,5]),dict(dofs=[1]),dict(join=False)]:
            with self.assertRaises(ValueError):generate(dict(self.d,couplings=[c,dict(link,**bad)]),self.m)


    def test_quad_and_mutations(self):
        item=self.d['items'][0]
        item['quad']=True
        item['attrs']=item['attrs'][:1]
        panel=self.m['I43']
        panel['mapping']['face']=[[7,2,3,8]]
        panel.update(regions=[[4]],elements=[[4,7,2,3,8]])
        raw=generate(self.d,self.m)
        self.assertIn(b'type=S4R',raw)
        audit(raw,self.d,self.m)
        with self.assertRaises(ValueError):
            audit(raw.replace(b'type=S4R',b'type=S4'),self.d,self.m)
        item['quad']=False
        with self.assertRaises(ValueError):generate(self.d,self.m)
        item['quad']=True
        panel['elements']=[[4,7,3,2,8]]
        with self.assertRaises(ValueError):generate(self.d,self.m)
