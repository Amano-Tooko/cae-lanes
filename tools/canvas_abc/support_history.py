import json, math, re
from assembly_inventory import inspect
from sol101 import require, digest


def canonical(raw):
    # Ignore only full comment lines and line endings. Keep blanks and field order.
    return b'\n'.join(x for x in raw.split(b'\n') if not x.startswith(b'**')).replace(b'\r\n',b'\n')


def split(raw):
    core=canonical(raw)
    support={}
    info=inspect(core,support=support)
    require(not support['partial'] and len(support['names'])==1 and len(info['overlap'])<=len(support['fixed']),'unsupported boundaries')
    names={i for i,n in support['fixed']}
    require(len(names)==1 and '' not in names,'single instance required')
    name=names.pop()
    group=support['names'][0]
    for x in (name,group):
        require(re.fullmatch(r'[A-Z0-9_-]+',x),'unsupported identifier')
    header=rb'(?im)^\*Nset, nset='+group.encode()+rb', instance='+name.encode()+rb'(?:, generate)?[ \t]*\n'
    match,=re.finditer(header+rb'(?:[0-9, \t]+\n)+',core)
    return (core[:match.start()],core[match.end():],name,group),sorted(n for _,n in support['fixed'])


def excluding(raw,members):
    # Preserve original comments, encoding, CRLF/LF and all non-support bytes.
    identity,base=split(raw)
    _,_,owner,group=identity
    info=inspect(canonical(raw))
    removed={n for i,n in info['overlap'] if i==owner}
    require(removed and members and members==sorted(set(base)-removed),'not exact secondary exclusion')
    pattern=(rb'(?im)^(\*Nset, nset='+group.encode()+rb', instance='+owner.encode()+
             rb'), generate[ \t]*(\r?\n)[0-9, \t]+\r?\n')
    m,=re.finditer(pattern,raw)
    nl=m[2]
    rows=[b','.join(str(n).encode() for n in members[k:k+16]) for k in range(0,len(members),16)]
    data=raw[:m.start()]+m[1]+nl+nl.join(rows)+nl+raw[m.end():]
    require(split(data)==(identity,members) and not inspect(canonical(data))['overlap'],'failed reread')
    return data
