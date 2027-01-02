"""Six-instance, independent curved shell and beam parts. Preflight only."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from test_deck28 import sample
import deck28
from condition_studio import Study,assembly_links


def six():
    draft=dict(items=[],ties=[],couplings=[])
    meshes={}
    for i in range(3):
        d,m=sample()
        shell,beam=d['items']
        a,b='I'+str(10+i),'I'+str(25+i)
        shell.update(id=a,t=[i*12,0,0],angle=0)
        beam.update(id=b,t=[i*12,0,0],angle=0)
        sm,bm=m['I43'],m['I8']
        sm['nodes'][-1][-1]=1
        bm['nodes'].append([10,6,-3,0])
        bm['elements'].append([22,2,10])
        bm['regions'].append([22])
        bm['mapping']['edge'].append([2,10])
        bm['mapping']['point'].append([10])
        beam['attrs'].append(copy.deepcopy(beam['attrs'][0]))
        meshes.update({a:sm,b:bm})
        draft['items']+=[shell,beam]
        draft['ties'].append(dict(master=[a,'face',0],slave=[b,'edge',0],
                                  faces=[0,1],adjust=True,side='SPOS'))
        draft['couplings'].append(dict(region=['I'+str(10+(i+1)%3),'edge',2],
            control=[b,'point',2],rp=[i*12+6,-3,0],dofs=[1,2,3,4,5]))
    return draft,meshes


def review(d,m):
    raw=deck28.generate(d,m)
    deck28.audit(raw,d,m)
    s=Study(deck28.generate(d,m,base_only=True))
    s.midsurface=True
    rows,points=assembly_links(s,d)
    for step,vec in enumerate(([0,0,-1],[1,0,0]),1):
        rows.append(dict(kind='gravity',name='G'+str(step),step=step,value=9810,xyz=vec))
        for name in ('I10','I12'):
            region=dict(instance=name,mesh=s.revs[name],kind='nodeSet',ids='part/EDGE0')
            rows.append(dict(kind='fix',name='Base'+name+str(step),step=step,
                             region=region,dofs=[1,2,3,4,5,6]))
    return s,dict(steps=['Vertical','Side'],points=points,rows=rows)


class MultiPreflight(unittest.TestCase):
    def test_separate_files(self):
        with TemporaryDirectory() as tmp:
            d,m=six()
            for name,mesh in m.items():
                (Path(tmp)/(name+'.json')).write_text(json.dumps(mesh),encoding='utf8')
            parts={p.stem:json.loads(p.read_bytes()) for p in Path(tmp).glob('*.json')}
            self.assertEqual(len(parts),6)
            s,q=review(d,parts)
            raw,report=s.build(q)
            self.assertEqual(raw.count(b'*Kinematic\n1, 1\n2, 2\n3, 3\n4, 4\n5, 5\n*'),3)
            self.assertFalse(report['eligible'])
            del parts[d['items'][1]['id']]
            with self.assertRaises(ValueError):
                review(d,parts)

    def test_six(self):
        s,q=review(*six())
        raw,info=s.build(q)
        self.assertFalse(info['eligible'])
        self.assertEqual(raw.count(b', GRAV, 9810,'),2)
        self.assertEqual(raw.upper().count(b'*KINEMATIC'),3)
        self.assertEqual(raw.upper().count(b'ADJUST=YES'),3)
        self.assertEqual(raw.upper().count(b'*BOUNDARY'),2)

    def test_reject(self):
        for attr,v in [('control',['I25','point',0]),('rp',[0,0,9]),
                       ('dofs',[1,2,2]),('region',['I12','edge',2])]:
            d,m=six()
            d['couplings'][0][attr]=v
            with self.assertRaises(ValueError):
                review(d,m)
        for field,v in [('mesh','stale'),('ids','part/EDGE2')]:
            s,q=review(*six())
            q['rows'][7]['region'][field]=v
            if field=='mesh':
                with self.assertRaises(ValueError):s.build(q)
            else:
                raw,report=s.build(q)
                self.assertIsNone(raw)
                self.assertEqual(report['error'],'conflict')
        s,q=review(*six())
        q['rows'][6]['xyz']=[1,1,0]
        with self.assertRaises(ValueError):s.build(q)
