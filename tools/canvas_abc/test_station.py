"""Exercise both listeners. Optional real three-level Gmsh/CalculiX solve."""
import argparse
import base64
import concurrent.futures
import gzip
from http.client import HTTPConnection
import json
import secrets
import threading
import sys
from unittest.mock import patch
import time

import desktop
from station import gateway, Link

BAR = dict(v=[0,0,0,60,0,0,60,20,0,0,20,0,0,0,10,60,0,10,60,20,10,0,20,10],
           t=[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],
           fix=10, load=6, force=[2000,0,0], E=200000, nu=0, volume=12000, refine=False)


def call(port, path, data=None, token=None, expected=200, **headers):
    c=HTTPConnection('127.0.0.1',port,timeout=20)
    if token:
        headers['X-CAE-Phone']=token
    headers['Content-Type']='application/json'
    c.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers)
    res=c.getresponse()
    raw=res.read()
    c.close()
    assert res.status==expected and not res.getheader('Access-Control-Allow-Origin'), (path,res.status)
    return json.loads(raw)


def run(solve):
    clock=[0]
    fake=Link(None,{},lambda:clock[0])
    owner=secrets.token_hex(32)
    def claim(code, client=owner):
        return dict(code=code.split('-')[1],client=client)
    with patch.dict(sys.modules,{'qrcode':None}):
        fallback=fake.control('issue')
    assert not fallback['pixels'] and fallback['pair']
    code=fake.control('issue')['pair']
    clock[0]=120
    assert fake.exchange(claim(code))[0]==410
    code=fake.control('issue')['pair']
    bad=claim(code)
    bad['code']=str((int(bad['code'])+1)%10**12).zfill(12)
    for _ in range(6):
        assert fake.exchange(bad)[0]==403
    assert fake.exchange(claim(code))[0]==410
    code=fake.control('issue')['pair']
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(lambda _:fake.exchange(claim(code)),range(6)))
    assert sorted(s for s,_ in results)==[200]+[410]*5
    clock[0]+=3601
    assert fake.control('status')['devices']==0
    print('PAIR_LIFETIME_OK 120s, six guesses, atomic consumption, session expiry')
    root=desktop.OUT/'station-qa'/secrets.token_hex(8)
    root.mkdir(parents=True)
    with desktop.server(root,solids=True) as pc, gateway(pc) as link:
        port=link.port
        threading.Thread(target=pc.serve_forever,daemon=True).start()
        def manage(action):
            return call(pc.server_port,'/manage',{'action':action},**{'X-Canvas-Session':pc.token,'Origin':'http://'+pc.host})
        print('PROBE',link.engines)
        try:
            call(pc.server_port,'/manage',{'action':'issue'},expected=403)
            call(port,'/pair',expected=403)
            call(port,'/',expected=403)
            call(port,'/pair',{},expected=403,Origin='https://other.invalid')
            call(port,'/pair',{},expected=403,Host='other.invalid')
            call(port,'/fem-options',token='invalid',expected=403)
            call(port,'/pair',{'command':'bad'},expected=400)
            def register(client):
                ticket=manage('issue')
                assert ticket['pixels'] and ticket['port']==port
                req=claim(ticket['pair'],client)
                token=call(port,'/pair',req)['token']
                call(port,'/pair',req,expected=410)
                call(port,'/fem-options',token=token)
                call(port,'/manage',{'action':'issue'},token,403)
                call(port,'/submit',{},token,403)
                return token
            a=register(owner)
            b=register(secrets.token_hex(32))
            assert manage('status')['devices']==2
            if solve:
                assert call(port,'/fem-options',token=a)['solid']
                job=dict(id=secrets.token_hex(16),project=secrets.token_hex(16),params=BAR,index=0,action='start')
                def send(token=a,**kw):
                    return call(port,'/solid-job',{**job,**kw},token)
                call(port,'/solid-job',{**job,'command':'bad'},a,422)
                call(port,'/solid-job',{**job,'id':'../bad'},a,422)
                assert send()['status']=='running'
                assert send()['status'] in ('running','done')
                call(port,'/solid-job',{**job,'project':secrets.token_hex(16)},a,422)
                assert send(b,action='poll')['status']=='missing'
                again=register(owner)
                call(port,'/fem-options',token=a,expected=403)
                observed=set()
                for _ in range(600):
                    ans=send(again,action='poll')
                    if ans['status']!='running':
                        break
                    observed.add((ans['stage'],ans['level']))
                    time.sleep(.15)
                assert ans['status']=='done',ans
                print('RECOVERED',job['id'],sorted(observed),flush=True)
                for i in range(3):
                    reply=send(again,action='field',index=i)
                    assert reply['id']==job['id'] and reply['project']==job['project'] and reply['index']==i
                    r=json.loads(gzip.decompress(base64.b64decode(reply['data'])))
                    assert abs(r['energy']-3)<1e-5 and abs(r['tip'][0]-.003)<1e-8
                    assert abs(r['reaction'][0]+2000)<1e-3 and max(abs(s[0]-10) for s in r['S'])<1e-4
                    print('FIELD',r['level'],len(r['X']),len(r['T']),r['tip'][0],r['reaction'][0],r['energy'])
                    assert send(b,action='field',index=i)['status']=='missing'
                jobs=list(root.glob('phones/*/solid/*/request.json'))
                assert len(jobs)==1
                print('SINGLE_JOB',jobs[0].parent.relative_to(desktop.OUT))
                field=jobs[0].parent/'2/field.json'
                original=field.read_bytes()
                try:
                    field.write_bytes(b'{}')
                    assert send(again,action='field',index=2)['status']=='failed'
                finally:
                    field.write_bytes(original)
                a=again
            call(port,'/unpair',{},a)
            call(port,'/fem-options',token=a,expected=403)
            assert manage('revoke')['devices']==0
            call(port,'/fem-options',token=b,expected=403)
            print('ISOLATED_GATEWAY_OK')
        finally:
            pc.shutdown()
    with desktop.server(root,solids=True) as pc, gateway(pc,engines={'Gmsh':'detected','CalculiX':'unverified'}) as limited:
        ticket=limited.control('issue')
        token=call(limited.port,'/pair',claim(ticket['pair']))['token']
        caps=call(limited.port,'/fem-options',token=token)
        assert not caps['solid'] and not caps['ccx'] and caps['engines']==limited.engines
        for route in ('/solid-job','/ccx','/check'):
            call(limited.port,route,{},token,403)
        print('UNAVAILABLE_SOLVERS_GATED')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--solve',action='store_true')
    run(cli.parse_args().solve)
