"""Local viewer data gates. Synthetic fields only, no commercial solver."""
import http.client
import importlib.util
import json
import math
import tempfile
import threading
import unittest
from pathlib import Path

from cae_lanes.viewer.__main__ import Handler, ThreadingHTTPServer
from examples.local_response import templates


class ResponseServerTests(unittest.TestCase):
    def test_local_routes(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            addr = f"127.0.0.1:{server.server_port}"
            safe = {"Origin": "http://"+addr, "X-CAE": "viewer",
                    "Content-Type": "application/json"}

            def request(route, headers=None):
                c = http.client.HTTPConnection(addr, timeout=3)
                try:
                    if headers is None:
                        c.request("GET", route)
                    else:
                        c.request("POST", route, "{}", headers)
                    r = c.getresponse()
                    return r.status, r.read()
                finally:
                    c.close()

            try:
                self.assertEqual(request("/response")[0], 404)
                self.assertEqual(request("/response-data", safe)[0], 404)
                server.responses = b'{"values":[1,2]}'
                status, page = request("/response")
                self.assertEqual(status, 200)
                self.assertIn(b"response.js", page)
                self.assertNotIn(b"app.js", page)
                for route in ("/response-data", "/model.f06", "/bar.odb",
                              "/../response/response.js", "/fields.json"):
                    self.assertEqual(request(route)[0], 404)
                for headers in ({}, dict(safe, Origin="http://untrusted.invalid"),
                                dict(safe, Host="untrusted.invalid"), dict(safe, **{"X-CAE": ""})):
                    self.assertEqual(request("/response-data", headers)[0], 403)
                self.assertEqual(request("/response-data", safe), (200, server.responses))
            finally:
                server.shutdown()

    def test_explicit_deck(self):
        for n in templates.BAR_N:
            deck = templates.bar(n)
            self.assertIn("*DYNAMIC, EXPLICIT", deck)
            self.assertIn("ALLKE, ALLIE, ALLAE, ETOTAL", deck)
            self.assertNotIn("*INCLUDE", deck)
            self.assertNotIn("MASS SCALING", deck)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is optional")
class FieldTests(unittest.TestCase):
    def test_odb_fields(self):
        import numpy as np
        from examples.local_response import serve
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for n in templates.BAR_N:
                folder = root/f"bar{n}"
                folder.mkdir()
                (folder/"bar.inp").write_text(templates.bar(n))
                (folder/"bar.sta").write_text("THE ANALYSIS HAS COMPLETED SUCCESSFULLY")
                nodes = [[4*i+j+1, i/n, y, z] for i in range(n+1)
                         for j, (y,z) in enumerate([(0,0),(.06,0),(.06,.06),(0,.06)])]
                cells = [[i+1, *range(4*i+1, 4*i+9)] for i in range(n)]
                t = np.linspace(0, 2*templates.PERIOD, 161)
                w = math.tau/templates.PERIOD
                shape = np.sin(np.array(nodes)[:, 1]*math.pi/2)
                u = np.outer(np.sin(w*t), shape)*(1+1/n**2)/w
                v = np.outer(np.cos(w*t), shape)
                fields = dict(nodes=nodes, cells=cells, samples=[
                    [float(time), a.tolist(), b.tolist()] for time,a,b in zip(t,u,v)])
                fields["energy"] = {
                    k: np.column_stack([t,7.02*y]).tolist()
                    for k,y in [("ETOTAL", np.ones_like(t)), ("ALLAE", t*0),
                                ("ALLKE", np.cos(w*t)**2), ("ALLIE", np.sin(w*t)**2)]
                }
                path = folder/"fields.json"
                path.write_text(json.dumps(fields))
            result = serve.explicit(root)
            self.assertEqual(len(result["cells"]), 32)
            for target in (cells[0], fields["samples"][27][1], fields["energy"]["ETOTAL"][44]):
                target[-1] += 1
                path.write_text(json.dumps(fields))
                with self.assertRaises(ValueError):
                    serve.explicit(root)
                target[-1] -= 1

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Triangulation needs Matplotlib")
    def test_pressure(self):
        from examples.local_response import serve
        import cmath
        with tempfile.TemporaryDirectory() as tmp:
            for size, n in [(3,12), (2,20)]:
                folder = Path(tmp)/f"duct{size}"
                folder.mkdir()
                path = folder/"StraightDuct_mock.csv"
                rows = [f"% Nodes,{3*n}", "% "+",".join(f"@ freq={f}" for f in templates.FREQ)]
                for i in range(n):
                    for j in range(3):
                        x,y = .9*i/(n-1), .12*j/2
                        row = [x,y]
                        for f in templates.FREQ:
                            p = cmath.exp(-2j*math.pi*f*x/(343*(1+.02j))) + .0001*size
                            row.extend([x,y,p.real,p.imag])
                        rows.append(",".join(map(str,row)))
                path.write_text("\n".join(rows))
            data = serve.acoustic(Path(tmp))
            self.assertEqual(len(data["xy"]),60)
            for bad in [rows[:-1], [*rows[:-1], rows[-1].rsplit(",",1)[0]+",1000"]]:
                path.write_text("\n".join(bad))
                with self.assertRaises(ValueError):
                    serve.acoustic(Path(tmp))
