"""Two free elastic rods in frictionless axial collision, SI."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import numpy as np

L, SIDE, GAP, SPEED = .4, .08, .02, 5.
E, RHO, END = 1e8, 1000., .006
LEVELS = (32, 64, 128)
MASS = L*SIDE**2*RHO
ONSET = GAP/(2*SPEED)
DURATION = 2*L/(E/RHO)**.5


def geometry(n):
    nodes, cells = [], []
    for side in range(2):
        start = len(nodes)+1
        for i in range(n+1):
            x = side*(L+GAP) + i*L/n
            for y, z in ((0, 0), (SIDE, 0), (SIDE, SIDE), (0, SIDE)):
                nodes.append([len(nodes)+1, x, y, z])
        for i in range(n):
            cells.append([len(cells)+1, *range(start+4*i, start+4*i+8)])
    return nodes, cells


def deck(n):
    nodes, cells = geometry(n)
    lines = ["*HEADING", "Symmetric impact of free elastic rods", "*NODE, NSET=ALLN"]
    lines.extend(", ".join(map(str, row)) for row in nodes)
    lines.append("*ELEMENT, TYPE=C3D8R, ELSET=BOTH")
    lines.extend(", ".join(map(str, row)) for row in cells)
    k = 4*(n+1)
    lines += ["*NSET, NSET=A, GENERATE", f"1,{k},1", "*NSET, NSET=B, GENERATE", f"{k+1},{2*k},1",
              "*SURFACE, TYPE=ELEMENT, NAME=LEFT", f"{n},S2",
              "*SURFACE, TYPE=ELEMENT, NAME=RIGHT", f"{n+1},S1",
              "*MATERIAL, NAME=ELASTIC", "*DENSITY", f"{RHO},", "*ELASTIC", f"{E},0.",
              "*SOLID SECTION, ELSET=BOTH, MATERIAL=ELASTIC", ",",
              "*SURFACE INTERACTION, NAME=HARD", "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=HARD",
              "*BOUNDARY", "ALLN,2,3", "*INITIAL CONDITIONS, TYPE=VELOCITY",
              f"A,1,{SPEED}", f"B,1,{-SPEED}", "*STEP, NAME=IMPACT, NLGEOM=YES",
              "*DYNAMIC, EXPLICIT", f", {END}",
              "*CONTACT PAIR, INTERACTION=HARD, MECHANICAL CONSTRAINT=KINEMATIC",
              "LEFT, RIGHT", f"*OUTPUT, FIELD, NUMBER INTERVAL={1000 if n >= 128 else 300}",
              "*NODE OUTPUT", "U,V", "*CONTACT OUTPUT", "CFORCE,CSTRESS",
              "*OUTPUT, HISTORY, FREQUENCY=1", "*ENERGY OUTPUT",
              "ALLKE, ALLIE, ALLAE, ETOTAL, ALLVD, ALLWK", "*END STEP"]
    return "\n".join(lines)+"\n"


def solve(root):
    exe = shutil.which("abaqus")
    if not exe:
        raise RuntimeError("Abaqus command unavailable")
    for n in LEVELS:
        folder = root/f"impact{n}"
        folder.mkdir(parents=True)
        (folder/"impact.inp").write_text(deck(n), encoding="ascii")
        shutil.copyfile(Path(__file__).with_name("impact_odb.py"), folder/"extract.py")
        for name, args in (("solve", ["job=impact", "cpus=1", "interactive"]),
                           ("read", ["python", "extract.py"])):
            with (folder/(name+".log")).open("wb") as log:
                subprocess.run([exe, *args], cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                               timeout=300, check=True)
            if name == "solve" and "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" not in (
                    folder/"impact.sta").read_text(errors="replace"):
                raise RuntimeError("Explicit status failed")
        hashes = {x: hashlib.sha256((folder/x).read_bytes()).hexdigest()
                  for x in ("impact.odb", "fields.json")}
        (folder/"run.json").write_text(json.dumps(hashes))
        print("Impact", n, "complete", flush=True)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def contact(records, k, frames):
    """Resultant on the right body. Never sum the pair into one force."""
    require(len(records) == frames, "Missing contact frames")

    def side(prefix, direction, start):
        rows = []
        for frame in records:
            raw, = [value for key, value in frame.items() if key.split() == [prefix, direction]]
            nodes, values = zip(*sorted(raw))
            require(list(nodes) == list(range(start, start+4)), "Wrong contact face")
            rows.append(values)
        return np.asarray(rows, float)

    right = side("CNORMF", "RIGHT/LEFT", k+1)
    left = side("CNORMF", "LEFT/RIGHT", k-3)
    force = right.sum(axis=1)
    require(np.allclose(right, -left, rtol=2e-5, atol=.01) and np.min(right) >= 0,
            "Unbalanced normal contact")
    for direction, start in (("RIGHT/LEFT", k+1), ("LEFT/RIGHT", k-3)):
        pressure = side("CPRESS", direction, start)
        require(np.allclose(pressure*SIDE**2/4, right, rtol=2e-5, atol=.01),
                "Contact pressure mismatch")
    return force


def energy_check(history, t, kinetic):
    energy = {}
    initial = MASS*SPEED**2
    for key in ("ALLKE", "ALLIE", "ETOTAL", "ALLAE", "ALLVD", "ALLWK"):
        a = np.asarray(history[key], float)
        require(a.shape == (len(history["ETOTAL"]), 2) and len(a) >= len(t) and
                np.array_equal(a[:, 0], np.asarray(history["ETOTAL"])[:, 0]) and
                np.isfinite(a).all() and np.all(np.diff(a[:, 0]) > 0) and
                a[0, 0] == 0 and a[-1, 0] == t[-1], "Incomplete impact energy")
        energy[key] = np.interp(t, *a.T)
    drift = float(max(abs(np.array(history["ETOTAL"])[:, 1]/initial-1)))
    require(drift < .01 and max(abs(energy["ALLWK"])) < 1e-5 and
            max(abs(energy["ALLAE"])) < .001*initial and
            max(abs(energy["ALLKE"]-kinetic)) < .001*initial and
            min(energy["ALLVD"]) >= 0 and max(energy["ALLVD"]) < .08*initial and
            max(abs(sum(energy[k] for k in ("ALLKE", "ALLIE", "ALLVD"))-initial)) < .025*initial,
            "Energy mismatch")
    return drift, {k: a.tolist() for k, a in energy.items()}


def sample(folder, n):
    require((folder/"impact.inp").read_text(encoding="ascii") == deck(n), "Wrong impact deck")
    require("THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in
            (folder/"impact.sta").read_text(errors="replace"), "Impact job incomplete")
    meta = json.loads((folder/"run.json").read_text())
    for name in ("impact.odb", "fields.json"):
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest() == meta[name],
                "Impact result changed")
    data = json.loads((folder/"fields.json").read_text())
    nodes, cells = geometry(n)
    require(data["cells"] == cells and np.allclose(data["nodes"], nodes, rtol=1e-6, atol=1e-9),
            "Impact geometry mismatch")
    t, u, v = map(np.array, zip(*data["samples"]))
    k = 4*(n+1)
    require(len(t) >= 150 and t[0] == 0 and abs(t[-1]-END) < 1e-9 and
            np.all(np.diff(t) > 0) and max(np.diff(t)) < 4e-5 and
            u.shape == v.shape == (len(t), 2*k) and np.isfinite(u).all() and np.isfinite(v).all(),
            "Incomplete impact fields")
    require(np.allclose(u[0], 0) and np.allclose(v[0, :k], SPEED) and
            np.allclose(v[0, k:], -SPEED) and np.max(abs(u)) < GAP and
            np.max(np.ptp(u.reshape(len(t), -1, 4), axis=2)) < 1e-7 and
            np.max(abs(u[:, :k]+u[:, k:].reshape(len(t), -1, 4)[:, ::-1].reshape(len(t), k))) < 1e-7,
            "Inconsistent axial fields")
    # Lump the mass of each element equally at its eight nodes.
    w = np.full(k, MASS/(4*n))
    w[:4] *= .5
    w[-4:] *= .5
    p, q = v[:, :k] @ w, v[:, k:] @ w
    kinetic = .5*(v[:, :k]**2 + v[:, k:]**2) @ w
    momentum = float(max(abs(p+q))/(MASS*SPEED))
    drift, energy = energy_check(data["energy"], t, kinetic)
    force = contact(data["contact"], k, len(t))
    gap = GAP + u[:, k:k+4].mean(1) - u[:, k-4:k].mean(1)
    loaded = np.flatnonzero(force > 0)
    require(len(loaded) > 40 and np.all(np.diff(loaded) == 1), "Missing contact interval")
    start, stop = int(loaded[0]), int(loaded[-1])
    duration = float(t[stop]-t[start])
    require(abs(t[start]-ONSET) < max(np.diff(t)) and abs(duration/DURATION-1) < .03 and
            min(gap) >= -1e-6 and max(abs(gap[loaded])) < .0004 and gap[-1] > .01 and
            max(abs(gap[:start] - (GAP-2*SPEED*t[:start]))) < 1e-6, "Invalid contact kinematics")
    central = (t > ONSET+.2*DURATION) & (t < ONSET+.8*DURATION)
    plateau = float(np.mean(force[central]))
    impulse = float(np.sum((force[:-1]+force[1:])*.5*np.diff(t)))
    impulse_error = abs(impulse/(2*MASS*SPEED)-1)
    closure = float(abs(impulse/(q[-1]-q[0])-1)) if q[-1] > q[0] else float("inf")
    require(abs(plateau*DURATION/(2*MASS*SPEED)-1) < .01 and momentum < 1e-5 and
            closure < .003 and impulse_error < .03 and abs(q[-1]/(MASS*SPEED)-1) < .06,
            "Momentum, plateau or impulse mismatch")
    return dict(n=n, x=t.tolist(), u=u.tolist(), v=v.tolist(), energy=energy, drift=drift,
                nodes=[row[1:] for row in data["nodes"]], cells=(np.array(cells)[:, 1:]-1).tolist(),
                force=force.tolist(), gap=gap.tolist(), start=start, stop=stop,
                left=(p/MASS).tolist(), right=(q/MASS).tolist(), duration=duration,
                impulse=impulse, impulseError=impulse_error, closure=closure, momentum=momentum,
                plateau=plateau, limit=float(np.max(abs(u))*1000), mass=MASS)


def verify(root):
    levels = [sample(root/f"impact{n}", n) for n in LEVELS]
    for a, b in zip(levels, levels[1:]):
        require(b["impulseError"] < a["impulseError"] and
                abs(b["right"][-1]-SPEED) < abs(a["right"][-1]-SPEED),
                "Impact refinement failed")
    return dict(**levels[-1], impulses=[r["impulse"] for r in levels])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root.resolve()
    solve(root)
    result = verify(root)
    print("Contact impulses (N s)", result["impulses"])
