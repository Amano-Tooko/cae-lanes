"""Two-dimensional lossless side branch benchmark, SI units."""
from pathlib import Path
import argparse
import json
import hashlib
import re
import numpy as np

L, H, CENTER, WIDTH, DEPTH, C = 1., .05, .5, .04, .2, 343.
A, B = CENTER-WIDTH/2, CENTER+WIDTH/2
FREQ = sorted(set(range(150, 751, 10)) | set(range(370, 451, 2)))
LEVELS = (3, 2, 1)


def solve(root):
    from cae_lanes.comsol import Comsol2D
    for level in LEVELS:
        folder = root / f"stub{level}"
        folder.mkdir(parents=True)
        shape = dict(upper=[(A, 0), (CENTER, 0), (B, 0)], y_bottom=-DEPTH, merge_fluid=True)
        m = Comsol2D("Silencer", L, H, workdir=str(folder), srcdir=str(folder), branch=shape)
        result = m.material(c0=C, eta=0).freqs(FREQ).mesh(auto_size=level).run()
        csv = Path(result._meta["csv"])
        meta = dict(elements=result._meta["elems"], sha256=hashlib.sha256(csv.read_bytes()).hexdigest())
        (folder/"run.json").write_text(json.dumps(meta))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def triangulate(xy):
    from matplotlib.tri import Triangulation
    # The T has re-entrant corners. Reject every triangle outside the two strips.
    ids = Triangulation(*xy.T).triangles
    v = xy[ids]
    main = (v[:, :, 1] >= 0).all(axis=1)
    stub = ((v[:, :, 0] >= A) & (v[:, :, 0] <= B)).all(axis=1)
    ids = ids[main | stub]
    v = xy[ids]
    area = abs(np.linalg.det(v[:, 1:]-v[:, :1])).sum()/2
    require(abs(area - L*H - WIDTH*DEPTH) < 1e-9 and len(np.unique(ids)) == len(xy),
            "Invalid junction coverage")
    return ids


def decompose(x, z, f):
    """Positive time convention. Exclude two heights on each side of junction."""
    def fit(mask):
        matrix = np.exp((2j*np.pi*f/C)*np.outer(x[mask], [-1, 1]))
        require(mask.sum() >= 6 and np.linalg.cond(matrix) < 10, "Insufficient wave fit")
        a, b = np.linalg.lstsq(matrix, z[mask], rcond=None)[0]
        return a, b, np.max(abs(matrix @ [a, b] - z[mask]))

    inc, ref, upstream = fit(x < A - 2*H)
    out, reverse, downstream = fit(x > B + 2*H)
    require(abs(inc) > 1e-8 and abs(out) > 1e-12, "Unresolved wave amplitude")
    r, t = abs(ref/inc), abs(out/inc)
    imbalance = abs(r*r+t*t-1)
    residual = max(upstream, downstream, abs(reverse))/abs(inc)
    require(imbalance < .0001 and residual < .001, "Wave fit or power balance failed")
    return inc, r, t, imbalance, residual


def two_probe_tl(x, y, z, f):
    """Independent TL from inlet pressure, a second microphone and the outlet."""
    k = 2*np.pi*f/C
    j = np.argmin(abs(x-min(.3, C/(4*f)))+5*abs(y-H))
    require(0 < x[j] < A-2*H and abs(np.sin(k*x[j])) > .5, "Poor microphone spacing")
    incoming = (z[x == 0].mean()*np.exp(1j*k*x[j])-z[j])/(2j*np.sin(k*x[j]))
    outlet = z[x == L].mean()
    require(abs(incoming) > 1e-8 and abs(outlet) > 1e-12, "Missing microphone pressure")
    return 20*np.log10(abs(incoming/outlet))


def sample(folder):
    from cae_lanes.comsol import read_comsol_csv
    paths = list(folder.glob("Silencer_*.csv"))
    require(len(paths) == 1, "Expected one pressure table per mesh")
    raw = paths[0].read_bytes()
    meta = json.loads((folder/"run.json").read_text())
    require(hashlib.sha256(raw).hexdigest() == meta["sha256"], "Pressure export changed")
    count = re.search(rb"(?m)^% Nodes,(\d+)", raw)
    data = read_comsol_csv(str(paths[0]))
    require(count and int(count[1]) == data.rows and data.freqs == FREQ and
            data._width == 4 and all(len(v) == 2+4*len(FREQ) for v in data._A),
            "Incomplete frequency export")
    rows = np.asarray(data._A)
    require(np.isfinite(rows).all(), "Invalid acoustic values")
    xy = rows[:, :2].round(10)
    x, y = xy.T
    require(len(np.unique(xy, axis=0)) == len(xy) and
            np.all((0 <= x) & (x <= L) & (-DEPTH <= y) & (y <= H) &
                   ((y >= 0) | ((x >= A) & (x <= B)))), "Invalid duct coordinates")
    triangles = triangulate(xy)
    require(meta["elements"] == len(triangles), "Mesh size mismatch")
    fields, fits, probes = [], [], []
    for i, f in enumerate(FREQ):
        block = rows[:, 2+i*4:6+i*4]
        require(np.array_equal(block[:, :2].round(10), xy), "Shifted acoustic field")
        z = block[:, 2] + 1j*block[:, 3]
        require(np.max(abs(z[x == 0] - 1)) < 1e-5, "Invalid inlet pressure")
        inc, r, t, imbalance, err = decompose(x, z, f)
        fits.append([r, t, imbalance, err])
        probes.append(two_probe_tl(x, y, z, f))
        pressure = z/inc  # re-reference phase and amplitude to 1 Pa incident wave
        fields.append(np.column_stack((pressure.real, pressure.imag)).tolist())
    r, t, imbalance, residual = np.array(fits).T
    tl = -20*np.log10(t)
    probe_error = float(max(abs(tl-probes)))
    require(probe_error < .005, "Two-probe TL disagrees")
    peak = int(tl.argmax())
    freq = np.array(FREQ)
    ideal = C/(4*DEPTH)
    reference = 10*np.log10(1+(WIDTH/(2*H)*np.tan(2*np.pi*freq*DEPTH/C))**2)
    far = abs(freq-ideal) > 120
    require(abs(freq[peak]/ideal-1) < .05 and tl[peak] > 25 and
            max(abs(tl[far]-reference[far])) < 1.2, "Quarter-wave check failed")
    tip = int(np.argmin((x-CENTER)**2 + (y+DEPTH)**2))
    require(np.hypot(*fields[peak][tip]) > 2, "Disconnected side branch")
    return dict(x=FREQ, xy=xy.tolist(), triangles=triangles.tolist(), p=fields,
                tip=tip, inlet=int(np.argmin(x**2+(y-H/2)**2)),
                exit=int(np.argmin((x-L)**2+(y-H/2)**2)),
                tl=tl.tolist(), r=r.tolist(), t=t.tolist(), peak=peak, ideal=ideal,
                elements=meta["elements"], balance=float(max(imbalance)),
                residual=float(max(residual)), probeError=probe_error,
                farError=float(max(abs(tl[far]-reference[far]))))


def verify(root):
    levels = [sample(root/f"stub{size}") for size in LEVELS]
    coarse, mid, fine = levels
    require(coarse["elements"] < mid["elements"] < fine["elements"], "No acoustic refinement")
    # In a lossless duct a zero of transmission has unbounded TL. Test absolute
    # transmission convergence and the notch frequency, not the sampled peak dB.
    def distance(a, b):
        return float(max(abs(np.subtract(a["t"], b["t"]))))
    delta = distance(mid, fine)
    off = abs(np.array(FREQ)-FREQ[fine["peak"]]) > 20
    off_err = float(max(abs(np.subtract(mid["tl"], fine["tl"])[off])))
    require(delta < min(.01, distance(coarse, mid)) and off_err < .35 and
            abs(FREQ[mid["peak"]]-FREQ[fine["peak"]]) <= 2, "Insufficient mesh agreement")
    return dict(**fine, delta=delta, offError=off_err, midTL=mid["tl"],
                midElements=mid["elements"], midPeak=mid["peak"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root.resolve()
    solve(root)
    result = verify(root)
    print("Discrete TL peak:", FREQ[result["peak"]], "Hz", result["tl"][result["peak"]], "dB")
