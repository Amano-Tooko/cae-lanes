"""Read-only regression on a six-file native curved shell/beam fixture.

Run with the isolated fixture directory, never a user project. No solve.
"""
import argparse
from copy import deepcopy
from pathlib import Path

import assembly28
import deck28
from condition_studio import Study, assembly_links


def build(draft, meshes, second="I11"):
    base = deck28.generate(draft, meshes)
    audit = deck28.audit(base, draft, meshes)
    study = Study(deck28.generate(draft, meshes, base_only=True))
    study.midsurface = True
    rows, points = assembly_links(study, draft)
    for step, direction in enumerate(([0, 0, -1], [1, 0, 0]), 1):
        rows.append(dict(kind="gravity", name="G"+str(step), step=step,
                         value=9810, xyz=direction))
        for name in ("I10", second):
            edge = dict(instance=name, mesh=study.revs[name], kind="nodeSet", ids="part/EDGE4")
            rows.append(dict(kind="fix", name="Base"+name+str(step), step=step,
                             region=edge, dofs=[1, 2, 3, 4, 5, 6]))
    raw, report = study.build(dict(steps=["Vertical", "Side"], points=points, rows=rows))
    return raw, report, audit


def inspect(root):
    db = assembly28.Workspace(root)
    state, pending = db.current(assembly28.key("six-preprocess"))
    assert not pending and not state["failed"]
    d, m = deepcopy(state["draft"]), state["meshes"]
    assert len({item["source"] for item in d["items"]}) == 6
    for name in ("I10", "I11", "I12"):
        xyz = m[name]["nodes"]
        assert len({round(y, 2) for _, x, y, z in xyz}) > 10
        assert all(abs(x*x+y*y-324) < .01 for _, x, y, z in xyz)
    # Two cross-instance vertex anchors plus three distinct reference points.
    for name, x in (("I10", 0), ("I11", 60)):
        d["couplings"].append(dict(region=[name, "sphere", 0], rp=[x, 18, 20],
                                   radius=7.1, dofs=[1, 2, 3, 4, 5]))
    assembly28.validate(db.parts, d, "mesh")
    raw, report, audit = build(d, m)
    assert raw and not report["eligible"] and report["readback"]["points"] == 3
    assert raw.count(b"*Kinematic\n1, 1\n2, 2\n3, 3\n4, 4\n5, 5\n") == 5
    assert raw.count(b"adjust=YES") == 3
    assert raw.count(b", GRAV, 9810, 0, 0, -1") == raw.count(b", GRAV, 9810, 1, 0, 0") == 1
    rejected, conflict, _ = build(d, m, "I12")
    assert not rejected and conflict["error"] == "conflict"
    assert {r["instance"] for r in conflict["conflicts"]} == {"I12"}
    for idx, change in [(0, dict(rp=[42, 0, 41])), (-1, dict(radius=.01)),
                        (-1, dict(rp=[0, 18, 20])), (1, dict(dofs=[1, 1]))]:
        bad = deepcopy(d)
        bad["couplings"][idx].update(change)
        try:
            assembly28.validate(db.parts, bad, "mesh")
            build(bad, m)
        except ValueError as exc:
            print("rejected", change, str(exc))
        else:
            raise AssertionError(change)
    print(audit, report["readback"], report["proof"], len(conflict["conflicts"]))
    return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required")
    assert inspect(args.fixture) == (args.fixture/"Study13.inp").read_bytes()
    import json
    captured = args.fixture.parent / "read6b"
    assert (captured/"Study13.inp").read_bytes() == (args.fixture/"Study13.inp").read_bytes()
    imported = json.loads((captured/"import.json").read_bytes())
    assert imported["steps"] == ["Initial", "VERTICAL", "SIDE"]
    assert sorted(imported["instances"].values()) == [[14, 13]]*3 + [[198, 352]]*3
    assert len(imported["conditions"]) == 24
    links = imported["links"]
    assert len(links) == 8
    for i in range(1, 9):
        tag = "CPX19R%d" % i
        value, = [v for k, v in links.items() if k.split("-")[0] == tag]
        assert "'suppressed': False" in value
        if i <= 3:
            assert "'adjust': ON" in value and tag+"AS" in value and tag+"BS" in value
        else:
            assert tag+"A" in value and tag+"BS" in value and "KINEMATIC" in value
            assert all("'%s': ON" % v in value for v in ("u1", "u2", "u3", "ur1", "ur2"))
            assert "'ur3': OFF" in value
    loads = imported["loads"]
    assert len(loads) == 2 and "DEACTIVATED" in loads["GRAVITY-1"]["SIDE"]
    for key, step, components in (("GRAVITY-1", "VERTICAL", (0., 0., -9810.)),
                                   ("GRAVITY-2", "SIDE", (9810., 0., 0.))):
        state = loads[key][step]
        assert "CREATED" in state
        assert all("'comp%d': %s," % (i, x) in state for i, x in enumerate(components, 1))
    print("CAE import: 6 parts, 3 adjusted ties, 5 kinematic links, two gravity cases")
