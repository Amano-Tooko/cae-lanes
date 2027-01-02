"""Reconstruct a reviewed mesh job and verify the saved receipt without starting a solver."""
import argparse
from pathlib import Path
import json
import hashlib
import numpy as np
from general import inspect, token
from general_geometry import Catalog


def require(ok, why):
    if not ok:
        raise ValueError(why)


def audit(folder, library):
    def read(name):
        return json.loads((folder/name).read_bytes())

    def sha(name):
        return hashlib.sha256((folder/name).read_bytes()).hexdigest()

    j=read('status.json')
    require(j['jobId']==folder.name and j['caseId']=='assembly' and j['revision']==5
            and j['state']=='completed' and j['exitCode']==0 and j['artifacts']=='complete','journal')
    s=j['settings']
    require(token(j['geometry'],s)==j['digest'],'settings')
    require(all(not i['seed'] for i in s['items']),'audit uses mesh input only')
    cat=Catalog(library)
    _,view,preview=inspect(cat,s)
    require(preview and j['proof']==view['inp'],'unapproved setup')
    # Substitute the one-time name suffix only. Do not normalize real input bytes.
    expected=preview[0].replace(b'PREVIEW',j['marker'].encode('ascii'))
    require((folder/'axial.inp').read_bytes()==expected and j['summary']['inp']==sha('axial.inp'),'deck')
    require(sha('preview.json')==j['fieldHash'],'field preview')
    for name,stamp in j['stamps'].items():
        require(Path(name).name==name and (folder/name).stat().st_mtime_ns==stamp,'changed output')
    require((folder/'axial.odb').stat().st_size>0 and b'THE ANALYSIS HAS COMPLETED SUCCESSFULLY'
            in (folder/'axial.sta').read_bytes(),'solver completion')
    require(b'***ERROR' not in (folder/'axial.dat').read_bytes().upper(),'DAT')
    v=read('preview.json')
    require(v['sourceJob']==folder.name and v['staticCount']==s['steps'],'field job')
    raw=read('odb.json')
    require(raw['version']=='Abaqus/Standard 2022' and len(raw['results'])==len(j['summary']['results'])
            ==len(v['hashes'])==s['steps'],'native steps')
    print(folder.name,sha('axial.inp'),sha('axial.odb'),j['verdict'],'warnings',j['summary']['warnings'])
    for k,(r,ref) in enumerate(zip(raw['results'],j['summary']['results'])):
        require(r['name']==ref['name']=='S'+str(k+1)+j['marker'] and r['time']==1,'step identity')
        name='u%d.bin'%k
        require(sha(name)==v['hashes'][k],'field integrity')
        x=np.frombuffer((folder/name).read_bytes(),'<f4').reshape(-1,3)
        peak=float(np.linalg.norm(x,axis=1).max())
        require(len(x)==sum(len(o['xyz']) for o in view['objects']) and peak==ref['peak']
                and r['rf']==ref['rf'] and np.linalg.norm(np.array(r['rf'])+preview[2][k])<.01,'field / force balance')
        print(k+1,'|U|max mm',peak,'RF N',r['rf'],'M0 N mm',r.get('originMoment'))
    return j


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('--library',type=Path,default=Path(__file__).resolve().parents[2]/'examples/pocket-workstation')
    args=cli.parse_args()
    audit(args.folder.resolve(),args.library.resolve())
