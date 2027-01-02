"""Explicit restricted REVIEW extension. No promotion of a diagnostic record."""
import shutil
from pathlib import Path
import numpy as np
import deck28, four26, static29, mechanics22, support29
from sol101 import require
from native_review09 import key


def unpack(state,s):
    cfg={k:v for k,v in s.items() if k!='regional'}
    sel=support29.selection(state,cfg['regions'])
    require(s['regional']['stamp']==sel['stamp'] and cfg['exclude']==sel['blocked'],'support drift')
    return cfg


def references(state):
    return [i for i,c in enumerate(state['draft']['couplings'],1) if 'control' not in c]


def resources(plan):
    n=plan['nodes']
    elems=sum(plan['sizes'].values())
    rows=plan['rows']
    stress=rows-n*(6+plan['modes'])
    # Conservative journal envelope incl. mesh, headers and descriptor strings.
    journal=160*(n+elems)+144*(rows-stress)+320*stress+1048576
    working=1024**3+rows*400+elems*2048
    scratch=working*3+journal*2
    require(0<stress and journal<=192000000 and working<=2*1024**3,'journal or working set envelope')
    return dict(journal=journal,working=working,scratch=scratch)


def capacity(root,budget):
    require(shutil.disk_usage(root).free>=budget['scratch'],'insufficient scratch space')
    import os
    if os.name=='nt':
        import ctypes
        buf=(ctypes.c_ulonglong*8)()
        buf[0]=ctypes.sizeof(buf)
        require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)) and
                buf[2]>=budget['working'],'available physical memory')
    else:
        require(os.sysconf('SC_AVPHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')>=budget['working'],'available physical memory')


def screen(state):
    r=state['stressCopy']
    cfg=unpack(state,r['settings'])
    require(r['source']==state['proof'] and r['revision']==state['version'] and r['eligible'] is False
            and four26.enabled(state),'unsupported regional study')
    d,ms=state['draft'],state['meshes']
    deck28._validate(d,ms)
    four26.mapping(state)
    groups,hits=static29.review_regions(state,cfg)
    require(len(hits)==r['excluded'] and max(t[0] for t in cfg['steps'])<=20000,'review limits')
    pairs=deck28.point_pairs(d['couplings'])
    require(pairs and sorted(i for pair in pairs for i in pair)==references(state)
            and d['ties'] and all(t['slave'][1]=='edge' for t in d['ties']),'unsupported dependencies')
    world={x['id']:deck28._world(x,ms[x['id']]) for x in d['items']}
    fixed={(a,n,k) for a,k,ns in groups for n in ns}
    for c in d['couplings']:
        require(c['dofs']==[1,2,3,4,5,6],'released patch')
        a=c['region'][0]
        ids=list(deck28.targets(c,ms,world))
        require(len(ids)>=3 and np.linalg.matrix_rank([world[a][i]-world[a][ids[0]] for i in ids],tol=1e-6)>=2,'patch rank')
        if 'control' in c:
            b=c['control'][0]
            n,=deck28._members(ms,c['control'],('point',))
            require(all((b,n,k) not in fixed for k in c['dofs']),'clamped control')
    info=mechanics22.evaluate(state,groups,cfg['steps'])
    require(info['rank']==info['columns'],'free component')
    return info


def supports(state):
    groups,_=static29.review_regions(state,unpack(state,state['stressCopy']['settings']))
    masks={}
    for a,k,ids in groups:
        for i in ids:masks.setdefault((a,i),set()).add(k)
    return masks


def check_kinematics(state,ctrl,data):
    ms=state['meshes']
    world={x['id']:deck28._world(x,ms[x['id']]) for x in state['draft']['items']}
    fixed=supports(state)
    for frame,step in zip(ctrl,data['steps']):
        ur={(a,n):np.array(v) for a,n,v in frame['rotation']}
        require(len(ur)==len(frame['rotation']) and set(ur)=={(a,n) for a in world for n in world[a]}
                and all(v.shape==(3,) and np.isfinite(v).all() for v in ur.values()),'missing rotations')
        u={(a,n):np.array(v) for a,n,v in step['fields']['U']}
        for node,dofs in fixed.items():
            require(all(abs(ur[node][d-4])<1e-9 for d in dofs if d>3),'constrained rotation')
        for i,c in enumerate(state['draft']['couplings'],1):
            if 'control' in c:
                b=c['control'][0]
                n,=deck28._members(ms,c['control'],('point',))
                disp,rot=u[b,n],ur[b,n]
            else:
                disp,rot=(np.asarray(dict(frame[k])[i]) for k in ('U','UR'))
            a=c['region'][0]
            for n in deck28.targets(c,ms,world):
                require(np.linalg.norm(u[a,n]-disp-np.cross(rot,world[a][n]-c['rp']))<1e-8
                        and np.linalg.norm(ur[a,n]-rot)<1e-9,'kinematic mismatch')
