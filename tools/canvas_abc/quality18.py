"""Extra pre-solve check for native 4-node shell faces.

Acute angle between the two centre tangents of the bilinear mapping. The
45..135 degree screening interval comes from the Abaqus 2022 DAT notes.
This cannot replace the solver's diagnostics or clear another check.
"""
import numpy as np


def screen(view):
    issues=[]
    checked=0
    for obj in view['objects']:
        faces=[(label,ids) for label,side,ids in obj['faces'] if len(ids)==4]
        if not faces:
            continue
        xyz=np.asarray(obj['xyz'],dtype=float)
        ids=np.asarray([indices for _,indices in faces])
        if (ids.dtype.kind not in 'iu' or ids.min()<0 or ids.max()>=len(xyz)
                or xyz.shape!=(len(xyz),3) or not np.all(np.isfinite(xyz))):
            raise ValueError('invalid shell face')
        a,b,c,d=xyz[ids].transpose(1,0,2)
        u,v=(b-a)+(c-d),(d-a)+(c-b)
        angles=np.degrees(np.arctan2(np.linalg.norm(np.cross(u,v),axis=1),
                                     np.abs(np.sum(u*v,axis=1))))
        if not np.all(np.isfinite(angles)):
            raise ValueError('invalid centre tangents')
        checked+=len(angles)
        for i in np.flatnonzero(angles<45):
            issues.append(dict(instance=obj['name'],element=faces[i][0],
                               acuteDegrees=float(angles[i])))
    return dict(checked=checked,issues=issues)


if __name__=='__main__':
    import json
    import sys
    from pathlib import Path
    from general_survey import report
    from sol101 import digest
    raw=Path(sys.argv[1]).read_bytes()
    print(json.dumps(dict(input=digest(raw),**screen(report(raw))),allow_nan=False))
