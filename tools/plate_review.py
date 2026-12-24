"""Independent mesh and response diagnostics on existing DAT/mesh outputs."""

import argparse
import json
import math
from dataclasses import replace
from pathlib import Path
from cae_lanes import plate as m


def responses(folder, p, g, abaqus):
    text = (folder / "plate.dat").read_text(errors="replace")
    fields = m.parse(text, g, abaqus)
    row, _, _ = m.evaluate(p, g, text, abaqus)
    u = fields["U"]
    force = m.loads(p, g)
    work = sum(force[n] * u[n][0] for n in force)
    crown = min(g["xy"], key=lambda n: math.dist(g["xy"][n], (0, p.diameter / 2)))
    neighboring = [i for i, c in g["tri"].items() if crown in c[:3]]
    s = fields["S"]
    # Range across incident elements before nodal averaging.
    extrapolated = [m.recover({"tri": {i: g["tri"][i]}}, s, abaqus)[crown][0] for i in neighboring]
    row.update(
        loaded_mean_u1_mm=work / p.force,
        quarter_energy_Nmm=work / 2,
        crown_u2_mm=u[crown][1],
        incident_MPa=extrapolated,
    )
    if not abaqus:
        row["crown_patch_abs_s33_MPa"] = max(
            abs(s[i, j][2]) for i in neighboring for j in range(1, 10)
        )
    return row


def quality(g, p):
    q = []
    sizes = {}
    jumps = []
    outside = []
    for c in g["tri"].values():
        a, b, d = (g["xy"][n] for n in c[:3])
        det = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
        edges = [(c[j], c[(j + 1) % 3]) for j in range(3)]
        lengths = [math.dist(g["xy"][u], g["xy"][v]) for u, v in edges]
        q.append(2 * math.sqrt(3) * det / sum(v * v for v in lengths))
        for edge in edges:
            key = tuple(sorted(edge))
            if key in sizes:
                jumps.append(math.sqrt(max(det, sizes[key]) / min(det, sizes[key])))
            sizes[key] = det
        if a[0] > p.length / 4:
            outside.append(max(lengths))
    return dict(
        min_corner_quality=min(q), max_neighbor_size_ratio=max(jumps), max_far_mm=max(outside)
    )


def main(root, check):
    p = m.Plate()
    results = []
    for n in (6, 12, 24, 48, 96, 192, 384):
        folder = root / "plate" / f"arc-{n}"
        grid = m.read_grid(folder)
        row = dict(
            arc=n, quality=quality(grid, p), ccx=responses(folder, p, grid, False), thickness={}
        )
        if n >= 48:
            for t in (0.1, 0.5, 2.0):
                q = replace(p, thickness=t)
                d = root / "sensitivity" / f"{n}-{t}"
                inp = "\n".join(m.deck(q, grid)) + "\n"
                if not check:
                    d.mkdir(parents=True, exist_ok=False)
                    (d / "plate.inp").write_text(inp, encoding="ascii")
                    m.calculix.run_ccx(d, m.calculix.solver(strict=True), "plate")
                if (d / "plate.inp").read_text() != inp:
                    raise ValueError("changed input")
                row["thickness"][str(t)] = responses(d, q, grid, False)
                if (
                    "Job finished" not in (d / "solver.log").read_text()
                    or row["thickness"][str(t)]["force_error"] > 0.001
                ):
                    raise ValueError("thickness solve or balance failed")
        results.append(row)
    if check:
        for row in results:
            folder = root / "plate" / f"arc-{row['arc']}"
            grid = m.read_grid(folder)
            m.measure(p, folder, root / "abq")
            row["abaqus"] = responses(root / "abq" / folder.name, p, grid, True)
    (root / "diagnostics.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    main(args.root, args.compare)
