"""Two-mass MSC Nastran benchmark. SI units. Run from the source checkout."""
import argparse
import json
import math
import re
from pathlib import Path

from cae_lanes import nastran

JOBS = {"m103": 103, "f108": 108, "f111": 111, "t109": 109, "t112": 112,
        "f108c": 108, "t109c": 109}
K, C = 10000., 5.
FORCE = 10.


def grid(job):
    if job.startswith("f"):
        count = 700 if job.endswith("c") else 1400
        return [4 + i*28/count for i in range(count+1)]
    count = 4000 if job.endswith("c") else 8000
    return [i*2/count for i in range(count+1)]


def deck(job):
    sol = JOBS[job]
    case = ["SPC=1"]
    bulk = [
        "GRID,1,,0.,0.,0.", "GRID,2,,1.,0.,0.", "GRID,3,,2.,0.,0.",
        "SPC1,1,123456,1", "SPC1,1,23456,2,3",
        "CONM2,1,2,,1.", "CONM2,2,3,,1.",
        "CELAS2,3,10000.,1,1,2,1", "CELAS2,4,10000.,2,1,3,1",
    ]
    if sol in (103, 111, 112):
        case.append("METHOD=3")
        bulk.append("EIGRL,3,,,2")
    if sol == 103:
        case.append("VECTOR=ALL")
    else:
        case += ["DLOAD=4", "DISPLACEMENT(SORT2,REAL)=ALL"]
        bulk += ["CDAMP2,5,5.,1,1,2,1", "CDAMP2,6,5.,2,1,3,1", "DAREA,9,3,1,10."]
        axis = grid(job)
        if sol in (108, 111):
            case.append("FREQUENCY=5")
            bulk += [f"FREQ1,5,4.,{axis[1]-4:.2f},{len(axis)-1}", "RLOAD1,4,9,,,10",
                     "TABLED1,10", "+,0.,1.,40.,1.,ENDT"]
        else:
            case.append("TSTEP=5")
            bulk += [f"TSTEP,5,{len(axis)-1},{axis[1]},1", "TLOAD1,4,9,,LOAD,10",
                     "TABLED1,10", "+,0.,0.,.01,1.,.02,0.,2.,0.,+",
                     "+,ENDT"]
    return "\n".join([f"SOL {sol}", "CEND", f"TITLE=DUAL MASS {job.upper()}",
                      "ECHO=NONE", *case, "BEGIN BULK", *bulk, "ENDDATA", ""])


def solve(root, job):
    folder = root / job
    folder.mkdir()
    path = folder / "model.bdf"
    path.write_text(deck(job), encoding="ascii")
    r = nastran.execute(str(path), workdir=str(folder), extra_args=["batch=no","scr=yes","sdir=."])
    if r["verdict"] != "ok":
        raise ValueError(f"{job}: inspect solver output ({r['verdict']})")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(text, job):
    """Only the printed English tables requested by deck()."""
    require(nastran.judge_f06(text)["verdict"] == "ok", "Fatal or incomplete F06")
    require(len(re.findall(r"(?im)^[01 ]?[ \t]*\*[ *]*END OF JOB[ *]+$", text)) == 1,
            "Expected one final banner")
    require(f"DUAL MASS {job.upper()} " in text, "Unexpected job title")
    lines = iter(text.splitlines())
    if job == "m103":
        modes = {}
        mode = None
        for line in lines:
            if "CYCLES =" in line and "E I G E N V E C T O R" in line:
                mode = int(line.split()[-1])
                require(mode not in modes, "Repeated mode")
                modes[mode] = (float(line.split()[2]), {})
            row = line.split()
            if mode and len(row) == 8 and row[1] == "G":
                node = int(row[0])
                require(node not in modes[mode][1], "Repeated GRID")
                modes[mode][1][node] = float(row[2])
        require(set(modes) == {1, 2}, "Missing modes")
        for _, values in modes.values():
            require(set(values) == {1, 2, 3} and values[1] == 0, "Bad modal nodes")
        return [(f, [v[2], v[3]]) for f, v in (modes[1], modes[2])]

    freq = job.startswith("f")
    if freq:
        require("(REAL/IMAGINARY)" in text, "Complex format required")
    axis = grid(job)
    data = {1: [], 2: [], 3: []}
    node = None
    for line in lines:
        if "POINT-ID =" in line:
            node = int(line.split()[-1])
            require(node in data, "Unexpected point")
        row = line.split()
        if not node or "G" not in row:
            continue
        if freq and row[0] == "0":
            row = row[1:]
        require(len(row) == 8 and row[1] == "G", "Malformed data row")
        i = len(data[node])
        require(i < len(axis) and abs(float(row[0])-axis[i]) < 1e-7, "Wrong axis")
        x = float(row[2])
        if freq:
            imag = next(lines, "").split()
            require(len(imag) == 6, "Missing imaginary row")
            x = complex(x, float(imag[0]))
        require(math.isfinite(abs(x)), "Nonfinite response")
        data[node].append(x)
    require(all(len(y) == len(axis) for y in data.values()), "Missing samples")
    require(not any(data[1]), "Ground motion")
    return list(zip(data[2], data[3]))


def theory():
    import numpy as np
    lam, phi = np.linalg.eigh(K * np.array([[2., -1.], [-1., 1.]]))
    return np.sqrt(lam), phi


def reference(axis, freq):
    """Independent exact steady state or convolution with three shifted ramps."""
    import numpy as np
    w, phi = theory()
    alpha = C/K*w*w/2
    t = np.array(axis)[:, None]
    if freq:
        s = 2j*np.pi*t
        h = 1/(s*s + 2*alpha*s + w*w)
    else:
        wd = np.sqrt(w*w-alpha*alpha)

        def ramp(delay):
            x = np.maximum(t-delay, 0)
            b = 2*alpha/w**2
            return (x-b + np.exp(-alpha*x)*(b*np.cos(wd*x)
                    + (alpha*b-1)*np.sin(wd*x)/wd))/w**2

        h = (ramp(0)-2*ramp(.01)+ramp(.02))/.01
    return (h * FORCE * phi[1]) @ phi.T


def load(root, job):
    folder = root / job
    require((folder/"model.bdf").read_text(encoding="ascii") == deck(job), "Deck mismatch")
    return read((folder/"model.f06").read_text(encoding="utf8", errors="replace"), job)


def peaks(axis, signal):
    import numpy as np
    x, y = np.array(axis), np.asarray(signal)
    maxima = np.where((abs(y[1:-1]) > abs(y[:-2])) &
                      (abs(y[1:-1]) >= abs(y[2:])))[0]+1
    result = []
    for lo, hi in ((8, 12), (23, 29)):
        indices = maxima[(x[maxima] > lo) & (x[maxima] < hi)]
        require(len(indices) == 1, "Expected one local peak per band")
        i = indices[0]
        result.append(dict(hz=float(x[i]), amplitude_m=float(abs(y[i])),
                           phase_deg=float(np.angle(y[i], deg=True))))
    return result


def decay(t, y):
    import numpy as np
    indices = np.where((y[1:-1] > y[2:]) & (y[1:-1] > y[:-2]))[0]+1
    indices = indices[(t[indices] >= .6) & (y[indices] > 0)]
    require(len(indices) >= 10, "Insufficient free-decay peaks")
    slope, intercept = np.polyfit(t[indices], np.log(y[indices]), 1)
    return float(-slope), float(intercept)


def relative(x, y):
    import numpy as np
    return float(np.linalg.norm(x-y)/np.linalg.norm(y))


def verify(data):
    import numpy as np
    w, phi = theory()
    report = {"modes": [], "responses": {}}
    require(len(data["m103"]) == 2, "Expected two modes")
    for i, (hz, vector) in enumerate(data["m103"]):
        v = np.array(vector, dtype=float)
        require(v.shape == (2,) and np.isfinite(v).all() and np.linalg.norm(v) > 0,
                "Invalid eigenvector")
        v /= np.linalg.norm(v)
        mac = float((v @ phi[:, i])**2)
        ref = float(w[i]/(2*np.pi))
        require(mac >= .99999 and abs(hz/ref-1) <= 1e-5, "Modal mismatch")
        report["modes"].append(dict(hz=hz, theory_hz=ref, mac=mac,
                                    zeta=float(C*w[i]/(2*K)), vector=vector))
    dense = np.linspace(4, 32, 140001)
    true_peaks = peaks(dense, reference(dense, True)[:, 1])
    report["analytic_peaks"] = true_peaks
    rows = report["responses"]
    for job in list(JOBS)[1:]:
        freq = job.startswith("f")
        x = np.array(grid(job))
        y = np.asarray(data[job])
        ref = reference(x, freq)
        require(y.shape == ref.shape and np.isfinite(y).all(), "Bad response array")
        error = relative(y, ref)
        row = rows[job] = dict(samples=len(x), relative_l2=error)
        if freq:
            phase = float(np.max(abs(np.angle(y/ref, deg=True))))
            amp = float(np.max(abs(abs(y)/abs(ref)-1)))
            require(phase < .01 and amp < 1e-4, "Complex response mismatch")
            row.update(max_phase_error_deg=phase, max_amplitude_error=amp,
                       peaks=peaks(x, y[:, 1]))
            for p, q in zip(row["peaks"], true_peaks):
                require(abs(p["hz"]-q["hz"]) <= x[1]-x[0] and
                        abs(p["amplitude_m"]/q["amplitude_m"]-1) < .005,
                        "Peak resolution insufficient")
        else:
            i = np.argmax(abs(y[:, 1]))
            rate, _ = decay(x, y[:, 1])
            expected = float(C*w[0]**2/(2*K))
            peak_error = float(abs(abs(y[i, 1])/max(abs(ref[:, 1]))-1))
            require(error < (.01 if job.endswith("c") else .002) and
                    abs(rate/expected-1) < .01 and peak_error < .002,
                    "Transient error or decay mismatch")
            row.update(peak_m=float(abs(y[i, 1])), peak_time_s=float(x[i]),
                       peak_error=peak_error, decay_per_s=rate, theory_per_s=expected)
    for a, b in (("f108", "f111"), ("t109", "t112")):
        delta = relative(np.array(data[a]), np.array(data[b]))
        require(delta < 1e-4, "Direct/modal disagreement")
        report[a+"_vs_"+b] = delta
    for a, b in zip(rows["f108"]["peaks"], rows["f108c"]["peaks"]):
        require(abs(a["hz"]-b["hz"]) <= .040001 and
                abs(a["amplitude_m"]/b["amplitude_m"]-1) < .005, "Sweep not resolved")
    ratio = rows["t109"]["relative_l2"]/rows["t109c"]["relative_l2"]
    require(ratio < .5, "Time refinement insufficient")
    report["time_error_ratio"] = ratio
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--solve", action="store_true", help="Run seven licensed jobs")
    args = parser.parse_args()
    root = args.root.resolve()
    require(not args.output.exists(), "Use a fresh output directory")
    if args.solve:
        root.mkdir(parents=True, exist_ok=False)
        for job in JOBS:
            solve(root, job)
    data = {job: load(root, job) for job in JOBS}
    report = verify(data)
    from .plots import render
    args.output.mkdir(parents=True)
    render(args.output, data, report)
    (args.output/"verification.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    print("DYNAMICS_OK")


if __name__ == "__main__":
    main()
