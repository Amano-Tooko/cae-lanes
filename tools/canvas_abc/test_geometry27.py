"""Run explicitly for local sample preprocessing; no solver submission."""
from pathlib import Path
import unittest
from pure_geo import Library, register, check_step, key, fingerprint, read, TYPES, DOMAIN, settings


def exercise(folder,source,exe):
    folder.mkdir()
    m=register(folder,exe,source,fingerprint(source))
    lib=Library(folder)
    rev=key(m)
    g=m['geo']
    k=g['kind']
    who='test-client'
    op=dict(id=rev)
    def page(**kwargs):
        return lib.page(who,dict(op,**kwargs))
    assert page()['geo']['counts']==[0,0]
    args=dict(E=70000,nu=.32,material='Demo',density=2700,
              region=[DOMAIN[k],0],size=7,element=TYPES[k][-1])
    if k=='wire':
        args.update(radius=2,axis=[0,0,1])
    if k=='shell':
        args.update(thickness=2)
    for bad in [dict(id='bad'),dict(command='x'),dict(size=0),dict(E=0),dict(element='C3D8'),
                dict(region=['point',1]),dict(material='../etc')]:
        assert 'error' in page(base=rev,settings=dict(args,**bad))
    prior=rev
    counts=[]
    for size in (7,5):
        s=dict(args,size=size)
        if size==5 and k=='shell':
            s.update(element='S3',thickness=3)
        q=dict(base=prior,settings=s)
        p=page(**q)
        assert p['pending'] and page(**q)==p and 'mesh' not in p
        assert lib.page('other',op)['run']==0
        (_,req),=lib.pending()
        try:
            lib.execute(exe,req,'wrong')
            raise AssertionError()
        except ValueError:pass
        out=lib.execute(exe,req,key(req))
        print(k,out,flush=True)
        q=page()
        assert q['proof']==out['Mesh.inp']
        assert 'error' in page(base=prior,settings=dict(args,size=6))
        prior=q['version']
        counts.append(out['counts'])
    assert counts[1][1]>counts[0][1]
    file=folder/'geometry27'/m['source']/('original.'+m['format'])
    data=file.read_bytes()
    try:
        file.write_bytes(data+b'!')
        assert 'error' in page()
    finally:
        file.write_bytes(data)


class Geometry(unittest.TestCase):
    def test_bad_step(self):
        for data in [b'',b'ISO-10303-21;DATA;ENDSEC;END-ISO-10303-21;',b'../bad']:
            with self.assertRaises(ValueError):
                check_step(data)


    def test_region_and_material(self):
        g=dict(kind='wire',points=[[0,0,0],[24,0,0]])
        s=dict(region=['edge',0],material='Copper',density=8900,E=110000,nu=.32,
               radius=1,axis=[0,1,0],size=4,element='B31')
        self.assertEqual(settings(g,s),s)
        for k,v in [('region',['edge',False]),('axis',[1,0,0]),('axis',[0,2,0]),
                    ('radius',0),('nu',.5),('size',.002),('E',float('nan')),
                    ('material','a,b'),('element','S4R'),('source','a.cae')]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                settings(g,dict(s,**{k:v}))

    def test_shell(self):
        g=dict(kind='shell',points=[[0,0,0],[10,0,0],[10,10,0]])
        s=dict(region=['face',0],material='Steel',density=7850,E=210000,nu=.3,
               thickness=1,size=2,element='S3')
        self.assertEqual(settings(g,s),s)
        for edit in [dict(thickness=-1),dict(element='S4R'),dict(region=['face',1])]:
            with self.assertRaises(ValueError):
                settings(g,dict(s,**edit))


if __name__=='__main__':
    import sys
    for f in sys.argv[3:]:
        exercise(Path(sys.argv[2])/Path(f).stem,Path(f),Path(sys.argv[1]))
