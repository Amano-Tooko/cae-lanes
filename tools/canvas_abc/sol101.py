"""One operator-approved SOL 101 family. No remote decks, paths or commands."""
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

import h5py
import numpy as np

from cae_lanes.nastran import DISP_KEY, DOMAINS_KEY, judge_f06
from fem.channel import get, put

SPC = 'NASTRAN/RESULT/NODAL/SPC_FORCE'
FIELDS = ('projectId', 'revision', 'caseId', 'digest')
LIMIT = 192


def digest(data):
    return sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def case(project, revision, force, cells):
    """Fixed 60 x 20 x 10 patch test. End traction integrated on each Q4 face."""
    nx, ny, nz = cells
    require(type(revision) is int and revision > 0 and re.fullmatch('[a-z0-9-]{1,28}', project), 'catalog')
    require(force in (2000, -1000) and all(type(n) is int and 1 <= n <= 100 for n in cells)
            and (nx+1)*(ny+1)*(nz+1) <= 60000, 'catalog')
    # Use integral mm coordinates to keep the public deck simple and lossless.
    require(60 % nx == 20 % ny == 10 % nz == 0, 'catalog')
    obj = dict(projectId=project, revision=revision, caseId='tension' if force > 0 else 'compression',
               force=force, cells=list(cells), nodes=(nx+1)*(ny+1)*(nz+1))
    obj['digest'] = digest(deck(obj, 'BASE', 0))
    return obj


def deck(c, marker, base):
    nx, ny, nz = c['cells']
    lines = ['SOL 101','CEND','TITLE = POCKET-'+marker,'ECHO = NONE','SUBCASE 1',' SPC = 1',
             ' LOAD = 2',' DISPLACEMENT = ALL',' SPCFORCES = ALL','BEGIN BULK','MDLPRM,HDF5,2',
             'PARAM,PRGPST,NO','MAT1,1,200000.,,0.','PSOLID,1,1']
    def node(i,j,k):
        return base+1+(i*(ny+1)+j)*(nz+1)+k
    eid = 0
    for i in range(nx+1):
        for j in range(ny+1):
            for k in range(nz+1):
                q = node(i,j,k)
                lines.append(f'GRID,{q},,{60*i//nx}.,{20*j//ny}.,{10*k//nz}.')
                if not i:
                    lines.append(f'SPC1,1,123456,{q}')
                if i == nx:
                    w = (1 if j in (0,ny) else 2)*(1 if k in (0,nz) else 2)
                    lines.append(f"FORCE,2,{q},0,{c['force']*w/(4*ny*nz)},1.,0.,0.")
                if i*j*k:
                    eid += 1
                    a,b,c0,d,e,f,g,h = [node(x,y,z) for z in (k-1,k)
                                       for x,y in ((i-1,j-1),(i,j-1),(i,j),(i-1,j))]
                    lines.extend([f'CHEXA,{eid},1,{a},{b},{c0},{d},{e},{f},+',f'+,{g},{h}'])
    return ('\n'.join(lines+['ENDDATA',''])).encode('ascii')


def read_field(path, c, base):
    """Only the static subcase. Match the run-specific grid IDs before reading a display slice."""
    with h5py.File(path, 'r') as f:
        meta = f[DOMAINS_KEY][:]
        domain, = [int(r['ID']) for r in meta if r['SUBCASE']==1 and r['ANALYSIS']==1 and r['MODE']==0]
        def vectors(key, count):
            ds = f[key]
            require(ds.shape == (count,), 'shape')
            rows = ds[:]
            require((rows['DOMAIN_ID']==domain).all(), 'domain')
            ids = rows['ID'].astype(np.int64)
            idx = np.argsort(ids)
            require(np.array_equal(ids[idx], base+1+np.arange(count)), 'round')
            out = np.column_stack([rows[d] for d in 'XYZ'])[idx].astype(float)
            require(np.isfinite(out).all(), 'nonfinite')
            return out
        u = vectors(DISP_KEY,c['nodes'])
        nx,ny,nz = c['cells']
        # Some writers include zero rows for all unconstrained nodes.
        n = (ny+1)*(nz+1)
        count = len(f[SPC])
        require(count in (n,len(u)), 'shape')
        r = vectors(SPC,count)
    return u,r

def assess(c, u, r):
    nx,ny,nz = c['cells']
    n = (ny+1)*(nz+1)
    # Independent uniaxial elasticity solution for the nu=0 patch, no curve fit.
    w = np.ones((ny+1,nz+1))
    w[[0,-1],:] *= .5
    w[:,[0,-1]] *= .5
    w = w.ravel()/(ny*nz)
    tip = c['force']*60/(200000*200)
    err = u.copy()
    err[:,0] -= np.repeat(np.linspace(0,tip,nx+1),n)
    reactions = r.copy()
    reactions[:n,0] += w*c['force']
    du, dr = float(abs(err).max()), float(abs(reactions).max())
    return dict(tip=float(w@u[-n:,0]), reference=tip, rx=float(r[:,0].sum()), maxError=du,
                maxReactionError=dr, passed=bool(du<=1e-7 and dr<=1e-3 and abs(r[:,0].sum()+c['force'])<=.01))


def preview(c,u):
    nx,ny,nz = c['cells']
    # Exact nodal samples, downsampled for the phone, inclusive of every corner.
    x,y = [np.linspace(0,n,min(n,12)+1,dtype=int) for n in (nx,ny)]
    ids = [(i*(ny+1)+j)*(nz+1) for j in y for i in x]
    return dict(x=(60*x/nx).tolist(),y=(20*y/ny).tolist(),ux=u[ids,0].round(10).tolist())


def execute(path, folder, timeout):
    from cae_lanes.nastran import build_run
    run = build_run(folder/'patch.bdf', workdir=folder, nastran_exe=path)
    with (folder/'console.log').open('xb') as console:
        return subprocess.run([str(path),run['bdf']], cwd=folder, timeout=timeout,
                              stdin=subprocess.DEVNULL,stdout=console,stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).returncode


class Desk:
    """Each task needs a local decision. A transport retry can never create a second solve."""
    def __init__(self, station, executable=None, *, timeout=180, revision=1):
        self.station = station
        self.lock = station.lock
        self.timeout = timeout
        self.exe = executable
        self.mode='msc-unverified'
        require(executable is not None and executable.is_absolute() and executable.is_file()
                    and executable.name.lower()=='nastran.exe', 'Local nastran.exe required')
        self.cases = [case('axial-bar',revision,f,(12,4,2)) for f in (2000,-1000)]
        self.root = station.root.parent/('sol101-'+self.mode)
        self.reload()

    def reload(self):
        self.root.mkdir(mode=0o700,exist_ok=True)
        self.jobs = {}
        for path in sorted(self.root.glob('*/status.json')):
            j = get(path)
            require(path.parent.name==j['jobId'] and re.fullmatch('[0-9a-f]{32}',j['jobId']), 'journal')
            self.jobs[j['jobId']] = j
            if j['state']=='completed' and 'stamps' not in j:
                self.finish(j,'interrupted')
            if j['state'] in ('running','approval'):
                self.finish(j,'interrupted')

    def save(self,j,**fields):
        put(self.root/j['jobId']/'status.json',dict(j,**fields))
        j.update(fields)

    def finish(self,j,reason):
        self.save(j,state='failed',reason=reason,verdict='unchecked')

    def matches(self,j):
        return any(all(j[k]==c[k] for k in FIELDS) for c in self.cases)

    def pending(self):
        with self.lock:
            for j in self.jobs.values():
                if j['state']=='approval':
                    if time.time()-j['created']>120:
                        self.finish(j,'expired')
                    else:
                        yield j

    def input_digest(self,j):
        return digest(deck(j,'BASE',0))

    def approve(self,job,yes):
        with self.lock:
            j = self.jobs[job]
            if j['state']!='approval':
                return False
            if not yes or j['owner'] not in self.station.devices or not self.matches(j):
                self.finish(j,'denied')
                return False
            if time.time()-j['created']>120:
                self.finish(j,'expired')
                return False
            if any(x['state']=='running' for x in self.jobs.values()):
                return False
            if self.input_digest(j)!=j['digest']:
                self.finish(j,'changed')
                return False
            self.save(j,state='running')
            threading.Thread(target=self.run,args=(j,),daemon=True).start()
            return True

    def visible(self,j):
        public={k:v for k,v in j.items() if k not in ('owner','base','marker','hashes','fieldHash','stamps')}
        if j.get('projectId')=='rib-panel' and j.get('revision')==4 and isinstance(j.get('summary'),dict):
            # Keep the journal untouched. Never expose obsolete-derived metrics.
            brief=j['summary']
            public['summary']={k:brief[k] for k in
                ('nodes','peaks','modes','warnNodes','datBalance','inp','modelMass') if k in brief}
            if 'massError' in brief and j.get('phase')=='diagnostic' and not j.get('reason') and j.get('state')=='completed':
                public['verdict']='unchecked'
        return public

    def handle(self,owner,d):
        require(type(d) is dict and owner in self.station.devices, 'device')
        list(self.pending())
        rows = [j for j in self.jobs.values() if j['owner']==owner and self.matches(j)]
        op = d.get('op')
        if op=='list' and len(d)==1:
            recent=sorted(rows,key=lambda j:-j['created'])[:20]
            for j in recent:
                self.check_output(j)
            return dict(cases=self.cases,mode=self.mode,jobs=[self.visible(j) for j in recent])
        require(op in ('submit','get','field') and type(d.get('revision')) is int and
                set(d)=={'op','requestId',*FIELDS} and type(d['requestId']) is str and
                re.fullmatch('[a-f0-9]{32}',d['requestId']) and self.matches(d),'scope')
        j = next((v for v in self.jobs.values() if v['owner']==owner and v['requestId']==d['requestId']),None)
        if not j:
            require(op=='submit' and len(self.jobs)<LIMIT and
                    not any(v['state'] in ('running','approval') for v in rows),'unavailable')
            c = next(c for c in self.cases if c['digest']==d['digest'] and c['caseId']==d['caseId']
                     and c['projectId']==d['projectId'])
            job = secrets.token_hex(16)
            folder = self.root/job
            folder.mkdir(mode=0o700)
            # Disjoint 8-digit IDs within this station journal. Never reuse a previous H5.
            base = max((old['base'] for old in self.jobs.values()),default=0)+100000
            require(base<=99000000, 'journal')
            j = dict(**c,owner=owner,jobId=job,requestId=d['requestId'],created=time.time(),
                     state='approval',mode=self.mode,marker=secrets.token_hex(10).upper(),base=base,
                     reason='',exitCode=None,artifacts='unchecked',verdict='unchecked')
            self.save(j)
            self.jobs[job] = j
        require(all(d[k]==j[k] for k in FIELDS),'collision')
        self.check_output(j)
        if op=='field':
            require(j['state']=='completed','missing')
            return dict(jobId=j['jobId'],requestId=j['requestId'],digest=j['digest'],field=get(self.root/j['jobId']/'preview.json'))
        return self.visible(j)

    file_prefix = 'patch'

    def check_output(self,j):
        if j['state']!='completed':
            return
        root = self.root/j['jobId']
        try:
            # Small immutable receipts only. Never re-open giant result datasets on a phone poll.
            if (digest((root/'preview.json').read_bytes())==j['fieldHash'] and
                all((root/(self.file_prefix+ext)).stat().st_mtime_ns==stamp for ext,stamp in j['stamps'].items())):
                return
        except OSError:
            pass
        self.save(j,artifacts='invalid',summary=None)
        self.finish(j,'changed')

    def run(self,j):
        folder = self.root/j['jobId']
        bdf, log, h5 = (folder/('patch.'+ext) for ext in ('bdf','f06','h5'))
        try:
            if any(folder.glob('patch.*')):
                raise ValueError('stale')
            src = deck(j,j['marker'],j['base'])
            with bdf.open('xb') as f:
                f.write(src)
            with self.lock:
                if self.station.stop.is_set() or j['owner'] not in self.station.devices:
                    return self.finish(j,'denied')
            start = time.monotonic()
            rc = execute(self.exe,folder,self.timeout)
            with self.lock:
                self.save(j,exitCode=rc,elapsedMs=round((time.monotonic()-start)*1000))
            text = log.read_text('latin1') if log.is_file() and log.stat().st_size<64000000 else ''
            console = folder/'console.log'
            tail = ''
            if console.is_file():
                with console.open('rb') as f:
                    f.seek(max(0,console.stat().st_size-16000))
                    tail = f.read().decode('latin1')
            if re.search(r'LICENSE.{0,120}(DENIED|FAILED|NOT AVAILABLE|ERROR|UNAVAILABLE)|NO VALID LICENSE',
                         text+'\n'+tail,re.I):
                raise ValueError('license')
            if rc!=0:
                raise ValueError('process')
            if not text:
                raise ValueError('missing')
            verdict = judge_f06(text)['verdict']
            if verdict!='ok':
                raise ValueError('fatal' if verdict=='failed' else 'truncated')
            require('POCKET-'+j['marker'] in text and bdf.read_bytes()==src,'round')
            require(h5.is_file() and h5.stat().st_size>0,'missing')
            require(all(f.stat().st_mtime_ns>=bdf.stat().st_mtime_ns for f in (log,h5)), 'stale')
            stamps = {path.suffix:path.stat().st_mtime_ns for path in (bdf,log,h5)}
            u,r = read_field(h5,j,j['base'])
            summary = assess(j,u,r)
            display = folder/'preview.json'
            put(display,preview(j,u))
            hashes = {}
            for path in (bdf,log,h5):
                with path.open('rb') as handle:
                    h = sha256()
                    for block in iter(lambda:handle.read(1048576),b''):
                        h.update(block)
                    hashes[path.suffix]=h.hexdigest()
            with self.lock:
                self.save(j,state='completed',artifacts='complete',hashes=hashes,stamps=stamps,
                          fieldHash=digest(display.read_bytes()),summary=summary,
                          verdict='passed' if summary['passed'] else 'failed',
                          reason='' if summary['passed'] else 'numerical')
        except Exception as exc:
            reason = 'timeout' if isinstance(exc,subprocess.TimeoutExpired) else str(exc)
            with self.lock:
                self.save(j,artifacts='invalid')
                self.finish(j,reason if reason in {'missing','license','fatal','truncated','round','process',
                        'stale','timeout','shape','domain','nonfinite'} else 'invalid')
