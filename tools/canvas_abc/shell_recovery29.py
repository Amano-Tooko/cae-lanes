"""Explicit, read-only re-extraction of one terminated shell job. Never updates its journal."""
from pathlib import Path
import json
import shutil
from assembly28 import Workspace, key, clean as safe
from general import token
from native_axial import template, hashes, launch, read, clean
from shell_run29 import READER, audit
from sol101 import require,digest,FIELDS

ORIGINAL=('status.json','approval.json','axial.inp','read_odb.py','axial.dat','axial.sta','axial.msg',
          'axial.odb','solve.log','extract.log')
RECOVERED=('axial.odb','read_odb.py','odb.json')


class Recovery:
    mode='native-axial'

    def __init__(self,station,root,library,job,status_sha,odb_sha,input_sha):
        import re
        require(re.fullmatch('[a-f0-9]{32}',job),'job')
        self.station=station
        self.folder=safe(root/('station-'+station.room)/job)
        self.library=library
        self.original=hashes(self.folder,ORIGINAL)
        require([self.original[k] for k in ('status.json','axial.odb','axial.inp')]==
                [status_sha,odb_sha,input_sha],'changed')
        self.path=None
        self.validate()

    def validate(self):
        folder=self.folder
        require(all(safe(folder/k).is_file() for k in ORIGINAL) and hashes(folder,ORIGINAL)==self.original
                and not (folder/'axial.lck').exists(),'changed')
        j=json.loads((folder/'status.json').read_bytes())
        require(j['jobId']==folder.name and j['state']=='failed' and j['phase']=='read'
                and j['caseId']=='shell' and j['projectId']=='rib-panel' and j['revision']==5
                and j['engine']=='abaqus' and j['exitCode']==0 and j['owner'] in self.station.devices
                and j['proof']==self.original['axial.inp'] and j['digest']==token(j['geometry'],j['settings']),'scope')
        require(json.loads((folder/'approval.json').read_bytes())==
                {k:j[k] for k in ('jobId','owner','proof','review','requestId','settings','digest')},'approval')
        db=Workspace(self.library)
        s,pending=db.current(key(j['owner']))
        require(not pending and s['staticCopy']==j['review'] and j['review']['proof']==j['proof']
                and j['settings']==dict(shell=key([s['version'],s['proof'],s['staticCopy'],
                    digest(template(folder/'read_odb.py'))])),'changed')
        logs={k:read(folder,k) for k in ('solve.log','axial.dat','axial.sta','axial.msg')}
        for v in logs.values():clean(v)
        require('Abaqus JOB axial COMPLETED' in logs['solve.log'] and
                'THE ANALYSIS HAS BEEN COMPLETED' in logs['axial.dat'] and
                'THE ANALYSIS HAS COMPLETED SUCCESSFULLY' in logs['axial.sta'] and
                'is not JSON serializable' in read(folder,'extract.log'),'terminal')
        return j,s,sum(v.upper().count('***WARNING') for v in logs.values())

    def extract(self,exe,out):
        require(self.path is None and exe.is_absolute() and exe.name.lower()=='abq2022.bat' and exe.is_file(),'scope')
        self.validate()
        safe(out).mkdir()
        shutil.copyfile(self.folder/'axial.odb',out/'axial.odb')
        (out/'read_odb.py').write_bytes(template(READER))
        require(launch(out,'extract.log',[str(exe),'python','read_odb.py'],90)==0,'extract')
        if (out/'extract.log').stat().st_size:clean(read(out,'extract.log'))
        evidence=dict(original=self.original,files=hashes(out,RECOVERED))
        (out/'receipt.json').write_text(json.dumps(evidence,sort_keys=True))
        self.attach(out,digest((out/'receipt.json').read_bytes()))

    def attach(self,out,receipt):
        self.path=safe(out)
        self.receipt=receipt
        self.result()

    def result(self):
        j,s,warnings=self.validate()
        root=self.path
        raw=safe(root/'receipt.json').read_bytes()
        require(digest(raw)==self.receipt and all(safe(root/k).is_file() for k in RECOVERED),'changed')
        stamps=hashes(root,RECOVERED)
        require(stamps['axial.odb']==self.original['axial.odb'] and stamps['read_odb.py']==digest(template(READER))
                and json.loads(raw)==dict(original=self.original,files=stamps),'changed')
        data=json.loads((root/'odb.json').read_bytes())
        r=audit(s,data)
        r.update(inp=j['proof'],warnings=warnings,recovered=True)
        view={k:j[k] for k in (*FIELDS,'jobId','requestId','mode','created','proof','geometry','exitCode')}
        view.update(state='completed',phase='recovered',originalState=j['state'],originalReason=j['reason'],
                    artifacts='complete',summary=r,verdict='unchecked' if r['balanced'] else 'failed',
                    reason='' if r['balanced'] else 'numerical')
        return j['owner'],view,dict(data,sourceJob=j['jobId'],inp=j['proof'])

    def handle(self,owner,d):
        require(owner in self.station.devices and type(d)==dict and d.get('op') in ('list','get','field'),'scope')
        grant,view,data=self.result()
        require(grant==owner,'denied')
        if d=={'op':'list'}:
            return dict(cases=[],jobs=[view],mode=self.mode)
        ids={k:view[k] for k in (*FIELDS,'requestId')}
        require(d==dict(ids,op='get') or d==dict(ids,op='field'),'scope')
        if d['op']=='get':return view
        return dict(jobId=view['jobId'],requestId=view['requestId'],digest=view['digest'],field=data)
