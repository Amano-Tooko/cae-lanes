"""Native part workflow. Only the local operator can start CAE, never the phone."""
import argparse
from contextlib import contextmanager
import errno
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

if __name__ == '__main__':
    sys.path.insert(1, str(Path(__file__).resolve().parents[2]))

from assembly_copy import AssemblyCopy, once
from native_review09 import (Review, SCRIPT, begin, compare, key, read, snapshot, write)
from sol101 import require, digest
from edge_review14 import enroll


def filehash(path):
    require(not path.is_symlink() and path.is_file(), 'missing or linked file')
    return digest(path.read_bytes())


def code():
    return (SCRIPT.read_bytes().split(b'def run():')[0] +
            SCRIPT.with_name('cae_bare18.py').read_bytes())


def run(folder, launcher, source, result):
    require(launcher.is_file() and launcher.name.lower() == 'abq2022.bat' and
            folder.is_absolute() and str(folder).isascii(), 'local CAE 2022 required')
    # CAE may update the opened MDB header. Retain an unopened byte copy.
    shutil.copyfile(source, folder/'source.cae')
    shutil.copyfile(folder/'source.cae', folder/'origin.cae')
    require(filehash(folder/'origin.cae') == filehash(source),'input copy drift')
    with (folder/'parts.py').open('xb') as dst:
        dst.write(code())
    with (folder/'remesh.log').open('xb') as log:
        subprocess.run([str(launcher), 'cae', 'noGUI=parts.py'], cwd=folder,
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=400)
    require(not (folder/'failure.txt').exists() and (folder/result).is_file() and
            filehash(folder/'source.cae') == filehash(source), 'native operation failed')


def prepare(library, source, launcher, radius):
    require(library.is_dir() and not any(library.iterdir()) and not library.is_symlink()
            and str(library).isascii(), 'choose an empty local ASCII directory')
    root = library/'bare18'
    root.mkdir()
    # A read-only reference for validating the inherited geometric selections.
    # This reference must never be used as the working mesh.
    begin(root/'reference', source, launcher, radius)
    ref = Review(root/'reference')
    run(root, launcher, ref.base/'Review.cae', 'inventory.json')
    inv = read(root/'inventory.json')
    require(read(root/'before.json') == ref.rows and inv['counts'] == [[0, 0]]*len(inv['parts']),
            'unmeshed copy not verified')
    require(not needs_radius(ref) or ref.index['rules'], 'confirm RP radius and enroll again')
    once(root/'manifest.json', dict(reference=ref.rev, bare=filehash(root/'Bare.cae'),
                                    inventory=key(inv), script=digest(code())))
    return Parts(library)


def needs_radius(ref):
    from general_survey import report
    return bool(report((ref.base/'Review.inp').read_bytes())['info']['couplings'])


@contextmanager
def _selection_lock(root, timeout=3.0):
    """Serialize reread, cursor check and publication across local station processes."""
    # Use a stable inode, not the JSON file that will be atomically replaced.
    # Closing the descriptor releases the OS lock even after process termination.
    path = root/'selection.lock'
    require(not path.is_symlink(), 'linked selection lock')
    with path.open('a+b') as handle:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            def acquire():
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            def acquire():
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + timeout
        while True:
            try:
                acquire()
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError('selection busy, reopen to check progress') from exc
                time.sleep(.02)
        yield


class Parts:
    """Immutable unmeshed geometry plus one binding-scoped construction sequence."""
    def __init__(self, library):
        self.library = library
        self.root = library/'bare18'
        self.ref = Review(self.root/'reference')
        self.inv = read(self.root/'inventory.json')
        self.manifest = read(self.root/'manifest.json')
        self.rev = key(self.manifest)
        self.check()

    def check(self):
        self.ref.check()
        r = self.root
        require(not r.is_symlink() and read(r/'manifest.json') == self.manifest ==
                dict(reference=self.ref.rev, bare=filehash(r/'Bare.cae'),
                     inventory=key(self.inv), script=digest(code()))
                and read(r/'inventory.json') == self.inv and
                self.inv['counts'] == [[0, 0]]*len(self.inv['parts']), 'bare copy drift')

    def expected(self, owner):
        return dict(owner=key(owner), version=self.rev, parts=[], instances=[], assign=[])

    def plan(self):
        return [('parts', len(self.inv['parts'])), ('instances', len(self.inv['instances'])),
                ('assign', len(self.inv['parts']))]

    def verify(self, state, complete):
        require(set(state) == {'owner', 'version', 'parts', 'instances', 'assign'} and
                state['version'] == self.rev, 'registration drift')
        full = True
        for field, n in self.plan():
            a = state[field]
            require(type(a) is list and all(type(x) is int for x in a) and len(a) <= n
                    and a == list(range(len(a))) and (full or not a), 'incomplete or ambiguous selection')
            full = full and len(a) == n
        require(not complete or full, 'incomplete assembly')
        return full

    def request(self):
        self.check()
        request = read(self.root/'request.json')
        require(request == read(self.root/'selection.json'), 'selection drift')
        self.verify(request, True)
        return request

    def page(self, owner, q):
        self.check()
        with _selection_lock(self.root):
            return self._selection(owner, q)

    def _selection(self, owner, q):
        path = self.root/'selection.json'
        if not path.exists():
            write(path, self.expected(owner), create=True)
        state = read(path)
        require(state['owner'] == key(owner), 'other device')
        full = self.verify(state, False)
        wait = self.root/'request.json'
        if q != dict(native=self.rev, edits={}, queue=False):
            require(type(q) is dict and set(q) == {'native', 'step', 'cursor'} and
                    q['native'] == self.rev and q['cursor'] == key(state), 'stale selection')
            if full:
                require(q['step'] == 'generate', 'all regions assigned')
                if not wait.exists():
                    write(wait, state, create=True)
            else:
                field = next(k for k, n in self.plan() if len(state[k]) != n)
                require(not wait.exists() and q['step'] == field, 'incorrect sequence')
                state[field].append(len(state[field]))
                self.verify(state, False)
                write(path, state)
        require(not wait.exists() or read(wait) == state, 'changed mesh request')
        return dict(bare=True, parts=[dict(edges=p['edges'], faces=p['faces'], seed=p['seed'],
                        sections=len(p['sections']), layups=len(p['layups'])) for p in self.inv['parts']],
                    instances=[dict(part=i['part'], curves=i['curves']) for i in self.inv['instances']],
                    progress=[len(state[k]) for k, _ in self.plan()], cursor=key(state),
                    counts=self.inv['counts'], pending=wait.exists())


def generate(session, launcher, approval):
    request = session.request()
    require(key(request) == approval, 'approve this specific meshing request locally')
    dest = session.library/'native09'
    dest.mkdir()
    base = dest/'base'
    base.mkdir()
    ref = session.ref
    shutil.copyfile(session.root/'Bare.cae', dest/'trusted.cae')
    write(base/'selection.json', request)
    write(base/'inventory.json', session.inv)
    write(base/'regions.json', ref.index['rules'])
    write(base/'before.json', ref.rows)
    run(base, launcher, dest/'trusted.cae', 'generated.json')
    require(read(base/'selection.json') == request == session.request() and
            filehash(dest/'trusted.cae') == session.manifest['bare'], 'registration changed')
    delta = compare(ref.base,base,ref.rows,{},regenerated=True)
    require(not delta['flags'] and all(min(row)>0 for row in read(base/'generated.json')),
            'invalid global mesh')
    write(dest/'index.json',dict(source=filehash(dest/'trusted.cae'),base=snapshot(base),
                                  script=filehash(SCRIPT),rules=ref.index['rules']))
    review=Review(dest)
    enroll(review,launcher)
    # Restore the exact assembly whose instance activations were selected on the phone.
    copy=AssemblyCopy(review)
    require(copy.names==[p['name'].upper() for p in session.inv['parts']] and
            [a['NAME'] for _,a,r in copy.inventory]==[x['name'].upper() for x in session.inv['instances']],
            'export order changed')
    for k,op in [('parts','add'),('instances','create')]:
        for idx in request[k]:
            copy.action(None,op,idx)
    copy.action(None,'position',[0]*len(copy.inventory))
    record=copy.action(None,'draft',copy.defaults)
    require(record['original'] and not record['eligible'], 'unreviewed draft')
    once(copy.root/'observer.json',request['owner'])
    from quality18 import screen
    delta['shellScreen'] = screen(copy.view)
    once(session.root/'receipt.json',dict(request=approval, globalMesh=copy.pose, native=review.rev,
                                          delta=delta, inputs=key(copy.inputs)))
    return delta


def ready(session):
    record = read(session.root/'receipt.json')
    req = session.request()
    native = session.library/'native09'
    require(not native.is_symlink() and record['request']==key(req), 'wrong global request')
    copy=AssemblyCopy(Review(native))
    require(copy.rev==record['native'] and copy.pose==record['globalMesh'] and
            key(copy.inputs)==record['inputs'] and filehash(native/'trusted.cae')==session.manifest['bare']
            and read(copy.root/'observer.json')==req['owner'], 'wrong global mesh')
    return copy


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('library',type=Path)
    ap.add_argument('--cae',type=Path)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--prepare',type=Path,help='Operator-reviewed local meshed CAE to separate')
    mode.add_argument('--generate',metavar='REQUEST_SHA256')
    ap.add_argument('--rp-radius',type=float)
    args=ap.parse_args()
    if args.prepare:
        model=prepare(args.library,args.prepare,args.cae,args.rp_radius)
        print('Bare native parts',model.inv['counts'])
    elif args.generate:
        print(generate(Parts(args.library),args.cae,args.generate))
    else:
        p=Parts(args.library)
        print('Mesh request',key(p.request()),'source',p.manifest['bare'])
        if (p.root/'receipt.json').exists():print('Global INP',ready(p).pose)
