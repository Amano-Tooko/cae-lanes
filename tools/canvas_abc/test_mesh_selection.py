"""Small synthetic split beam. Mock only the commercial mesher's reviewed receipt."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from registered_analysis import candidate
from assembly_copy import AssemblyCopy
from native_review09 import key,write
from sol101 import digest
from test_registered_analysis import MESH,fixture


class MeshSelection(unittest.TestCase):
    def test_rebind_and_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=fixture(Path(tmp))
            source=s.guide
            def rpc(g,task,value):
                return s.page('device',dict(native=s.rev,editor=g,task=task,value=value))
            for i in range(2):
                rpc(source,'add',i)
                rpc(source,'create',i)
            rpc(source,'position',[0,0])
            old=rpc(source,'draft',s.defaults)
            self.assertEqual(rpc(source,'edge',0),dict(pending=True))
            with self.assertRaises(ValueError):
                s.page('second',dict(native=s.rev,editor=source,task='edge',value=0))
            raw=MESH.replace(b'120,0,0,4',b'119,0,0,2\n120,0,0,4\n122,0,0,7').replace(
                b'89,101,120\n92,120,132',b'81,101,119\n82,119,120\n83,120,122\n84,122,132').replace(
                b'89,92',b'81,82,83,84')
            k=digest(raw)
            edge=s.root/'edge-copy'
            edge.mkdir()
            for f in ['Local.inp','Review.inp']:(edge/f).write_bytes(raw)
            write(edge/'after.json',s.review.rows)
            write(edge/'refined.json',dict(s.edges[0],ids=[81,82,83,84]))
            proof=dict(proof=k,ids=[81,82,83,84])
            write(s.root/'edge-result.json',proof)
            with patch('edge_review14.check',return_value=proof):
                with self.assertRaises(ValueError):rpc(source,'mesh',{'from':old['proof'],'to':'a'*64})
                s.pin=old['proof']
                active=rpc(source,'mesh',{'from':old['proof'],'to':k})
                self.assertFalse(active['editor']['saved']['eligible'])
                self.assertEqual(active['editor']['regions'][1]['ids'],[81,82,83,84])
                with self.assertRaises(ValueError):rpc(source,'draft',s.defaults)
                with self.assertRaises(ValueError):candidate(s,'device',dict(native=s.rev,proof=old['proof']),old['proof'])
                local=active['guided']
                with self.assertRaises(ValueError):rpc(local,'position',[0,0])
                new=rpc(local,'draft',dict(s.defaults,sections={'1':[.21,'ALLOY']}))
                s=AssemblyCopy(s.review)
                s.pin=new['proof']
                view=s.page('device',dict(native=s.rev,queue=False,edits={}))
                self.assertTrue(view['editor']['saved']['eligible'])
                self.assertEqual(view['guided'],local)
                req=dict(native=s.rev,proof=new['proof'])
                with self.assertRaises(ValueError):candidate(s,'other',req,s.pin)
                data,model,spec=candidate(s,'device',req,s.pin)
                self.assertEqual(spec['mesh'],k)
                self.assertEqual(data,raw.replace(b'0.2\n',b'0.21\n'))
                self.assertEqual(model['info']['counts'],[9,5])
                with self.assertRaises(ValueError):rpc(local,'mesh',{'from':s.pin,'to':None})
                (edge/'Local.inp').write_bytes(MESH)
                with self.assertRaises(ValueError):candidate(s,'device',req,s.pin)
                (edge/'Local.inp').write_bytes(raw)
                restored=rpc(local,'draft',s.defaults)
                original=rpc(local,'mesh',{'from':restored['proof'],'to':None})
                self.assertEqual(original['guided'],source)
                self.assertEqual(original['editor']['saved']['proof'],old['proof'])
                with self.assertRaises(ValueError):rpc(local,'draft',s.defaults)
