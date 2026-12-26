"""A three-dimensional sonic black hole side branch. SI units."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import time

import numpy as np

L, H, W, R, DEPTH = .54, .06, .08, .032, .194
N, PITCH, THICK = 8, .022, .004
SPEED, RHO, ADMIT = 343., 1.21, .004
BORES = [.006+.020*(1-i/(N-1))**2 for i in range(N)]
FREQ = list(range(100, 1601, 10))
CHECK = [230, 240, 250, 590, 600, 610, 910, 920, 930, 1180, 1190, 1200,
         1400, 1410, 1420, 1430, 1600]


def dimensions(plain):
    if plain:
        return [R], [DEPTH]
    r, h = [], []
    for bore in BORES:
        r.extend([R, bore])
        h.extend([PITCH-THICK, THICK])
    return r+[R], h+[DEPTH-N*PITCH]


def java(folder, size, plain, frequencies):
    radii, heights = dimensions(plain)
    def seq(values):
        return ",".join(format(x, ".12g") for x in values)
    src = Path(__file__).with_name("Branch3D.java").read_text(encoding="utf8")
    params = dict(L=L, H=H, W=W, R=seq(radii), DY=seq(heights), SPEED=SPEED, RHO=RHO,
                  F=seq(frequencies), Z=RHO*SPEED/ADMIT, MESH=size,
                  OUT=folder.resolve().as_posix().replace('"', r'\"'))
    for name, value in params.items():
        src = src.replace(f"__{name}__", str(value))
    return src


def solve(folder, size, plain=False, frequencies=FREQ):
    from cae_lanes.comsol import COMSOL_BATCH, COMSOL_JAVAC, PLUGINS
    folder = folder.resolve()
    folder.mkdir(parents=True)
    source = folder/"Branch3D.java"
    source.write_text(java(folder, size, plain, frequencies), encoding="utf8")
    start = time.monotonic()
    for stage, command in [
        ("compile", [COMSOL_JAVAC, "-encoding", "UTF-8", "-cp", PLUGINS, str(source)]),
        ("solve", [COMSOL_BATCH, "-np", "4", "-inputfile", str(folder/"Branch3D.class"),
                   "-methodcall", "main"])]:
        log = folder/(stage+".log")
        with log.open("wb") as stream:
            result = subprocess.run(command, cwd=folder, stdout=stream, stderr=subprocess.STDOUT,
                                    timeout=1800)
        lines = [s for s in log.read_text(encoding="utf8", errors="replace").splitlines()
                 if "SBH|" in s]
        print(*(x for x in lines if "integral" not in x), sep="\n", flush=True)
        if result.returncode or (stage == "solve" and not any("SBH|done" in s for s in lines)):
            raise RuntimeError(f"3D {stage} failed, inspect local log")
    hashes = {f: hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in
              ("Branch3D.mph", "volume.txt", "Branch3D.java", "solve.log")}
    (folder/"run.json").write_text(json.dumps(hashes))
    print("Completed in %.1f s" % (time.monotonic()-start), flush=True)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_volume(text, frequencies):
    """Sectionwise export, 1-based tetrahedra, paired real and imaginary fields."""
    def count(name):
        m = re.search(r"(?m)^% "+name+r":\s+(\d+)\s*$", text)
        require(m, "Missing export dimensions")
        return int(m[1])
    n, ne = count("Nodes"), count("Elements")
    require(count("Dimension") == 3 and n >= 4 and ne >= 1 and
            count("Expressions") == 2*len(frequencies) and
            re.search(r"(?m)^% Length unit:\s+m\s*$", text), "Invalid 3D header")
    headers = re.findall(r"(?m)^% Data \((real|imag)\(acpr\.p_t\) \(Pa\) @ freq=([\d.]+)\)$", text)
    require([(k, float(f)) for k, f in headers] ==
            [(k, f) for f in frequencies for k in ("real", "imag")], "Incomplete phasors")
    chunks = re.split(r"(?m)^% (?:Coordinates|Elements \(tetrahedra\)|Data .*)\n", text)
    require(len(chunks) == 3+len(headers), "Expected 3D tetrahedra")
    xyz = np.fromstring(chunks[1], sep=" ").reshape(n, 3)
    cells = np.fromstring(chunks[2], sep=" ", dtype=int).reshape(ne, 4)-1
    fields = np.array([np.fromstring(row, sep=" ").reshape(n) for row in chunks[3:]])
    require(np.isfinite(xyz).all() and np.isfinite(fields).all() and
            np.array_equal(np.unique(cells), np.arange(n)), "Invalid volume values or ids")
    return xyz, cells, fields[::2]+1j*fields[1::2]


def exterior(cells):
    pattern = [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]
    faces = np.sort(cells[:, pattern].reshape(-1, 3), axis=1)
    ids, counts = np.unique(faces, return_counts=True, axis=0)
    require(counts.max() <= 2 and np.any(counts == 1), "Non-manifold or duplicate mesh")
    return ids[counts == 1]


def geometry(xyz, cells, plain):
    expected = [[0, -DEPTH, -W/2], [L, H, W/2]]
    require(np.allclose([xyz.min(0), xyz.max(0)], expected, atol=1e-9), "Duct size mismatch")
    tet = xyz[cells]
    volumes = abs(np.linalg.det(tet[:, 1:]-tet[:, :1]))/6
    radii, lengths = dimensions(plain)
    volume = L*W*H + np.pi*np.dot(np.square(radii), lengths)
    surface = np.pi*(2*np.dot(radii, lengths) + R**2 + abs(np.diff(np.square(radii))).sum())
    error = float(abs(volumes.sum()/volume-1))
    require(volumes.min() > 0 and error < .008, "Invalid tetrahedral volumes")
    shell = exterior(cells)
    # At every plate there must be an actual ring of vertices at the bore.
    if not plain:
        x, y, z = xyz.T
        distance = np.hypot(x-L/2, z)
        for i, bore in enumerate(BORES, 1):
            for depth in (i*PITCH-THICK, i*PITCH):
                require(np.count_nonzero((abs(y+depth) < 1e-8) &
                                         (abs(distance-bore) < 1e-7)) >= 4, "Missing aperture")
    return shell, error, surface


def process(xyz, p, frequencies, integral):
    """Plane-wave fit outside the junction and independent two-probe estimate."""
    x, y, z = xyz.T
    upstream, downstream = x < .14, x > L-.14
    inlet, outlet = x < 1e-9, x > L-1e-9
    require(max(abs(p[:, inlet]-1).ravel()) < 1e-5 and outlet.any(), "Invalid pressure inlet")
    fields, rows = [], []
    for hz, row, wall in zip(frequencies, p, integral):
        k = 2*np.pi*hz/SPEED
        def fit(mask):
            m = np.exp(1j*k*np.outer(x[mask], [-1, 1]))
            require(len(m) > 5 and np.linalg.cond(m) < 20, "Ill-conditioned wave fit")
            a, b = np.linalg.lstsq(m, row[mask], rcond=None)[0]
            return a, b, max(abs(m@[a, b]-row[mask]))
        inc, ref, up = fit(upstream)
        out, reverse, down = fit(downstream)
        require(abs(inc) > 1e-6 and abs(out) > 1e-7, "Vanishing incident or outgoing amplitude")
        r, t = abs(ref/inc), abs(out/inc)
        tl = -20*np.log10(t)
        residual = max(up, down, abs(reverse))/abs(inc)
        # Recompute incidence from pressure at x=0 and one upstream sample.
        j = np.argmin(abs(x-min(.112, SPEED/(4*hz))) + .01*(abs(z)+abs(y-H/2)))
        require(0 < x[j] < .14 and abs(np.sin(k*x[j])) > .12, "Invalid probe separation")
        a2 = (row[inlet].mean()*np.exp(1j*k*x[j])-row[j])/(2j*np.sin(k*x[j]))
        check = 20*np.log10(abs(a2/row[outlet].mean()))
        # Real wall impedance. The common 1/(2*rho*c) cancels in the power ratio.
        diss = ADMIT*wall/(abs(inc)**2*W*H)
        rows.append([tl, r*r, t*t, diss, abs(1-r*r-t*t-diss), residual, abs(check-tl)])
        fields.append(row/inc)
    data = np.array(rows).T
    require(data.shape == (7, len(frequencies)) and np.isfinite(data).all(), "Bad energy data")
    return data, np.asarray(fields)


def sample(folder, size, plain=False, frequencies=FREQ):
    meta = json.loads((folder/"run.json").read_text())
    for name in ("Branch3D.java", "Branch3D.mph", "volume.txt", "solve.log"):
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest() == meta[name],
                "3D result changed")
    def canonical(src):
        return re.sub(r'(?m)^    String out="[^"\n]*";$', '    String out="";', src)
    source = (folder/"Branch3D.java").read_text(encoding="utf8")
    require(canonical(source) == canonical(java(folder, size, plain, frequencies)),
            "Unexpected geometry or boundary conditions")
    log = (folder/"solve.log").read_text(encoding="utf8", errors="replace")
    require(all("SBH|"+flag in log for flag in ("domains=1 ", "up=1", "down=1", "solved", "done")),
            "Incomplete 3D job")
    xyz, cells, p = read_volume((folder/"volume.txt").read_text(encoding="utf8"), frequencies)
    count = re.search(r"SBH\|mesh=(\d+)", log)
    require(count and int(count[1]) == len(cells), "Mesh export mismatch")
    shell, volume_error, surface = geometry(xyz, cells, plain)
    rows = np.array([line.split()[-3:] for line in log.splitlines() if "SBH|integral " in line],
                    dtype=float)
    require(rows.shape == (len(frequencies), 3) and np.array_equal(rows[:, 0], np.arange(len(frequencies))) and
            np.max(abs(rows[:, 2]/surface-1)) < .01, "Incomplete branch wall integral")
    data, fields = process(xyz, p, frequencies, rows[:, 1])
    require(data[4].max() < .002 and data[5].max() < .01 and data[6].max() < .03 and
            min(data[3]) >= 0 and max(data[3]) <= 1 and min(data[0]) >= 0,
            "3D wall energy or wave check failed")
    return xyz, cells, shell, volume_error, data, fields


def peaks(tl):
    return np.flatnonzero((tl[1:-1] > tl[:-2]) & (tl[1:-1] > tl[2:]) & (tl[1:-1] > 3))+1


def pack(levels, control):
    import base64
    xyz, cells, shell, error, data, field = levels[-1]
    tl, reflected, transmitted, loss, balance, residual, probe = data
    medium = levels[-2][4][0]
    bins = peaks(tl)
    require(len(bins) >= 3, "Insufficient resolved TL peaks")
    for a, b in zip(levels, levels[1:]):
        left, right = peaks(a[4][0]), peaks(b[4][0])
        require(len(a[1]) < len(b[1]) and len(left) == len(right) and
                max(abs(left-right)) <= 1 and b[4][4].max() < a[4][4].max(),
                "Mesh refinement or peak locations inconsistent")
    ref = control[4][0]
    ref_peaks = peaks(ref)
    require(len(ref_peaks) and abs(FREQ[ref_peaks[0]]/(SPEED/(4*DEPTH))-1) < .08,
            "Plain tube control failed")
    # Float64 for every check. Only the browser playback buffer uses complex64.
    packed = base64.b64encode(np.ascontiguousarray(field, dtype="<c8").tobytes()).decode("ascii")
    return dict(pitch=PITCH, thick=THICK, radius=R, x=FREQ, xyz=xyz.tolist(), tet=cells.tolist(), skin=shell.tolist(),
                complex=packed, maximum=float(abs(field).max()), length=L, depth=DEPTH,
                bores=BORES, tl=tl.tolist(), reflected=reflected.tolist(),
                transmitted=transmitted.tolist(), loss=loss.tolist(), peak=int(tl.argmax()),
                peaks=bins.tolist(), balance=float(max(balance)), probeError=float(max(probe)),
                fitError=float(max(residual)), volumeError=error, midTL=medium.tolist(),
                delta=float(max(abs(tl-medium))), plainTL=ref.tolist())


def verify(root):
    levels = [sample(root/f"sbh{size}", size) for size in (4, 3, 2)]
    levels.append(sample(root/"fine", 1))
    plain = sample(root/"plain", 2, plain=True)
    result = pack(levels, plain)
    if (root/"sbh1").is_dir():
        spot = sample(root/"sbh1", 1, frequencies=CHECK)
        error = abs(spot[4][0]-levels[-1][4][0][[FREQ.index(hz) for hz in CHECK]])
        require(max(error) < .01, "Independent frequency subset mismatch")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--solve", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.solve:
        solve(root/"plain", 2, plain=True)
        for size in (4, 3, 2):
            solve(root/f"sbh{size}", size)
        solve(root/"fine", 1)
    result = verify(root)
    print("3D COMSOL results checked", len(result["tet"]), "tetrahedra")
    for i in result["peaks"]:
        print("%d Hz: %.5f dB, %.2f%% wall dissipation" %
              (FREQ[i], result["tl"][i], 100*result["loss"][i]))
    print("Max power residual", result["balance"], "Max TL mesh difference (dB)", result["delta"])
