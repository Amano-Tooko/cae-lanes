"""Make public figures from derived arrays, optionally refresh arrays from local raw jobs."""

import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.tri import Triangulation
from PIL import Image

PUBLIC = Path("docs/review")
INK, TEAL, RUST, SLATE = "#142c46", "#007c79", "#bd5129", "#58708c"
mpl.rcParams.update(
    {
        "font.size": 11,
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": "#9ab1c2",
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlecolor": INK,
        "axes.titleweight": "bold",
        "axes.titlepad": 13,
        "legend.frameon": False,
        "axes.axisbelow": True,
        "grid.color": "#dae2ea",
        "grid.linewidth": 0.7,
        "svg.fonttype": "none",
        "svg.hashsalt": "cae-lanes",
    }
)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def extract(root):
    from cae_lanes import plate as p, calculix as c

    data = {}
    c.check(root / "small")
    p.summarize(root / "plate", verify=True)
    for i, row in enumerate(read(root / "small/summary.json")["levels"], 1):
        b = c.Beam(load=1, nx=row["mesh"][0], ny=row["mesh"][1], nz=row["mesh"][2])
        u, _ = c.read_dat(root / f"small/level-{i}/beam.dat", b)
        side = np.array([[x, z, u[n][0], u[n][2]] for n, x, y, z in b.nodes() if y == 0])
        data[f"beam{i}"] = side.reshape(b.nx + 1, b.nz + 1, 4)
    for n in (6, 12, 24, 48, 96, 192, 384):
        d = root / f"plate/arc-{n}"
        g = p.read_grid(d)
        idx = sorted({k for v in g["tri"].values() for k in v[:3]})
        lut = {k: i for i, k in enumerate(idx)}
        data[f"xy{n}"] = np.array([g["xy"][k] for k in idx])
        data[f"cells{n}"] = np.array(
            [[lut[k] for k in v[:3]] for v in g["tri"].values()], dtype="int32"
        )
        if n == 384:
            for k, a in [("ccx", d)]:
                _, stress, rim = p.evaluate(
                    p.Plate(), g, (a / "plate.dat").read_text(errors="replace"), k == "abaqus"
                )
                data[k] = np.array([stress[i][0] for i in idx])
                data[k + "rim"] = np.array(rim)
    np.savez_compressed(PUBLIC / "fields.npz", **data)


def save(fig, name):
    fig.savefig(
        PUBLIC / (name + ".png"), dpi=205, facecolor="white", metadata={"Software": "cae-lanes"}
    )
    if name in ("beam", "curves"):
        fig.savefig(PUBLIC / (name + ".svg"), metadata={"Date": None, "Creator": "cae-lanes"})
    plt.close(fig)


def sheet(title, subtitle, rows=2, cols=2, w=12, h=7.6):
    fig, axes = plt.subplots(rows, cols, figsize=(w, h), squeeze=False)
    fig.subplots_adjust(left=0.075, right=0.96, bottom=0.102, top=0.80, wspace=0.29, hspace=0.63)
    fig.text(0.045, 0.922, title, fontsize=20, weight="bold")
    fig.text(0.045, 0.86, subtitle, color=SLATE, fontsize=11)
    return fig, axes.ravel()


def arrow(ax, x, y, dx, dy):
    ax.annotate("", (x + dx, y + dy), (x, y), arrowprops=dict(arrowstyle="-|>", color=RUST, lw=1.6))


def geom(ax, quarter=False):
    ax.set_aspect("equal")
    if not quarter:
        ax.add_patch(Rectangle((-150, -50), 300, 100, fc="#d1e6ed", ec=INK))
        ax.add_patch(Circle((0, 0), 10, fc="white", ec=INK))
        for y in (-40, -20, 0, 20, 40):
            for s in (-1, 1):
                arrow(ax, s * 150, y, s * 30, 0)
        ax.text(0, 59, "300 mm", ha="center")
        ax.text(0, -73, "100 mm wide    /    1 mm thick", ha="center")
        ax.annotate("Ø20", (7, 7), (40, 17), arrowprops=dict(arrowstyle="->", color=INK))
        ax.set(xlim=(-188, 188), ylim=(-83, 83))
    else:
        ax.add_patch(Rectangle((0, 0), 150, 50, fc="#d1e6ed", ec=INK))
        ax.add_patch(Circle((0, 0), 10, fc="white", ec=INK))
        ax.add_patch(Rectangle((-15, -15), 15, 26, fc="white", ec="none"))
        ax.add_patch(Rectangle((0, -15), 12, 15, fc="white", ec="none"))
        for y in range(0, 51, 10):
            arrow(ax, 150, y, 22, 0)
        ax.text(75, -12, "U2 = 0", ha="center")
        ax.text(-6, 30, "U1 = 0", rotation=90, va="center", ha="right")
        ax.text(150, 55, "10 MPa", color=RUST, ha="center")
        ax.plot(0, 10, "o", color=RUST)
        ax.annotate("S11 at (0, 10)", (1, 10), (33, 21), arrowprops=dict(arrowstyle="->"))
        ax.set(xlim=(-21, 177), ylim=(-18, 68))
    ax.axis("off")


def mesh(ax, n, field=None, limit=22):
    tri = Triangulation(*D[f"xy{n}"].T, triangles=D[f"cells{n}"])
    if field:
        obj = ax.tripcolor(
            tri, D[field], shading="gouraud", cmap="RdYlBu_r", vmin=-2, vmax=32, rasterized=True
        )
    else:
        obj = ax.triplot(tri, color=INK, lw=0.42)
    ax.set(xlim=(0, limit), ylim=(0, limit), aspect="equal")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    return obj


def beam_mesh(ax, i):
    x, z, _, _ = D[f"beam{i}"].T
    for a, b in [(x, z), (x.T, z.T)]:
        ax.plot(a, b, color=TEAL, lw=0.7)
    ax.set(xlim=(0, 200), ylim=(0, 10), xlabel="X (mm)", ylabel="Z (mm)")
    ax.set_title(f"{B[i - 1]['elements']:,} elements   /   first 200 mm", loc="left", fontsize=11)


def beam_field(ax, alpha=1):
    x, z, u, v = D["beam5"].T
    tri = []
    for i in range(x.shape[0] - 1):
        for j in range(x.shape[1] - 1):
            a = i * x.shape[1] + j
            k = a + x.shape[1]
            tri.extend([(a, a + 1, k), (k, a + 1, k + 1)])
    ax.plot([0, 1000, 1000, 0, 0], [0, 0, 10, 10, 0], color=SLATE, ls="--", lw=0.8)
    obj = ax.tripcolor(
        Triangulation((x + alpha * 100 * u).ravel(), (z + alpha * 100 * v).ravel(), tri),
        (alpha * v).ravel(),
        shading="gouraud",
        cmap="viridis",
        vmin=-1.91,
        vmax=0,
        rasterized=True,
    )
    ax.set(xlim=(-10, 1015), ylim=(-200, 26), xlabel="X (mm)", ylabel="Z (mm)")
    return obj


def kt(ax, upto=7, compare=False):
    for k, label, color, marker in [
        ("ccx", "CalculiX", TEAL, "o"),
        ("abaqus", "Abaqus", RUST, "s"),
    ]:
        if k == "abaqus" and not compare:
            continue
        ax.plot(
            arcs[:upto],
            [r[k]["kt_gross"] for r in P[:upto]],
            marker=marker,
            ls="-" if k == "ccx" else "--",
            color=color,
            label=label,
            ms=5,
            mfc="white",
        )
    ax.axhline(C["finite_gross"], ls=":", color=INK, label="Finite-width fit")
    ax.set_xscale("log", base=2)
    ax.set_xticks(arcs, arcs)
    ax.set(xlabel="Edges per quadrant", ylabel="Gross Kt", ylim=(3.05, 3.175), xlim=(5, 448))
    ax.grid()
    ax.legend(loc="lower right", fontsize=9)


def beam_plots():
    fig, ax = sheet(
        "01   /   Cantilever in bending",
        "Linear elasticity    •    1 N total tip load    •    E = 210 GPa    •    C3D8I    •    y = 0 face",
    )
    a = ax[0]
    a.add_patch(Rectangle((0, 0), 1000, 10, ec=INK, fc="#d1e6ed"))
    a.add_patch(Rectangle((-28, -20), 28, 51, hatch="////", ec=INK, fc="white"))
    arrow(a, 1000, 46, 0, -37)
    a.text(938, 33, "1 N", ha="right", color=RUST)
    a.text(500, 19, "1,000 mm   ×   10 mm   ×   10 mm", ha="center")
    a.text(0, -36, "Fixed face")
    a.text(1000, -36, "Distributed over tip nodes", ha="right")
    a.set(xlim=(-40, 1050), ylim=(-55, 55))
    a.axis("off")
    a.set_title("A    Load and support  /  schematic", loc="left")
    obj = beam_field(ax[1])
    ax[1].set_title("B    Displacement  /  deformation ×100", loc="left")
    fig.subplots_adjust(right=0.91)
    fig.colorbar(obj, ax=ax[1], label="U3 (mm)", fraction=0.04)
    for a, i in zip(ax[2:], (1, 3)):
        beam_mesh(a, i)
    save(fig, "beam")
    fig, ax = sheet(
        "02   /   Numerical checks",
        "A–B    1 N section means         C    100 N linear benchmark at node 1011         D    640 elements",
    )
    counts = [b["elements"] for b in B]
    for a in ax[:2]:
        a.set_xscale("log")
        a.set_xticks(counts, [str(c) for c in counts])
        a.set_xlabel("Solid elements")
        a.grid()
    ax[0].plot(counts, [-r["tip_mean_mm"] for r in B], "o-", color=TEAL, label="CalculiX")
    ax[0].axhline(-B[0]["theory_mm"], ls=":", color=INK, label="Euler–Bernoulli")
    ax[0].set_ylabel("Downward tip (mm)")
    ax[0].legend(fontsize=9)
    ax[1].plot(counts, [r["theory_error"] * 100 for r in B], "o-", color=TEAL, label="Theory error")
    ax[1].plot(
        counts[1:], [r["change"] * 100 for r in B[1:]], "s-", color=RUST, label="Mesh change"
    )
    ax[1].axhline(0.3, color=INK, ls=":", label="0.3% gate")
    ax[1].set_ylabel("Absolute difference (%)")
    ax[1].legend(fontsize=9)
    vals = [-ref[k] for k in ("node_1011_u3_mm", "theory_mm")]
    for i, v in enumerate(vals):
        ax[2].plot(v, i, "o", color=TEAL if i == 0 else RUST)
        ax[2].text(v + 0.05, i, f"{v:.4f}", va="center", fontsize=9)
    ax[2].set_yticks(range(2), ["CCX", "Theory"])
    ax[2].set(xlim=(189.3, 191), ylim=(-0.5, 1.5), xlabel="Downward displacement (mm)")
    ax[2].grid()
    drops = [L[f"{n}N_reduction"] * 100 for n in (1, 100)]
    ax[3].barh([0, 1], drops, height=0.42, color=[TEAL, RUST])
    ax[3].set_yticks([0, 1], ["1 N", "100 N"])
    ax[3].set(xlim=(0, 4.6), ylim=(-0.45, 1.45), xlabel="Reduction with NLGEOM (%)")
    for i, v in enumerate(drops):
        ax[3].text(v + 0.06, i, f"{v:.5f}%", va="center")
    for a, t in zip(
        ax,
        [
            "A    Displacement convergence",
            "B    Relative error",
            "C    Solid model and beam theory",
            "D    Geometric nonlinearity",
        ],
    ):
        a.set_title(t, loc="left")
    save(fig, "curves")


def plate_plots():
    fig, ax = sheet(
        "03   /   Central hole in tension",
        "CPS6    •    symmetry reduction    •    10 MPa gross stress    •    corner connectivity shown",
        2,
        3,
        w=14,
        h=7.5,
    )
    for a, quarter in zip(ax[:2], (False, True)):
        geom(a, quarter)
    ax[0].set_title("A    Full plate")
    ax[1].set_title("B    Quarter model")
    for a, n in zip(ax[2:], (6, 24, 96, 384)):
        mesh(a, n)
        a.set_title(f"{n} edges per quadrant", fontsize=11)
    save(fig, "geometry")
    fig, ax = sheet(
        "04   /   Local stress and convergence",
        "S11 in MPa    •    undeformed coordinates    •    identical input    •    384 edges per quadrant",
    )
    mesh(ax[0], 384)
    ax[0].set_title("A    Local mesh", fontsize=11)
    for a, k, t in [(ax[1], "ccx", "B    CalculiX 2.21")]:
        obj = mesh(a, 384, k)
        fig.colorbar(obj, ax=a, label="S11 (MPa)", fraction=0.035)
        a.set_title(t, fontsize=11)
    kt(ax[2])
    ax[2].set_title("C    Crown stress concentration", loc="left")
    angle, st = D["ccxrim"].T
    ax[3].plot(angle, st / 10, color=TEAL, label="Finite plate, d/W = 0.20")
    ax[3].plot(
        angle,
        1 - 2 * np.cos(2 * np.radians(angle)),
        ls="--",
        color=RUST,
        label="Kirsch, infinite plate",
    )
    ax[3].set(
        xlabel="Angle from tensile axis (degrees)",
        ylabel="Hoop / gross stress",
        xticks=[0, 15, 30, 45, 60, 75, 90],
    )
    ax[3].set_title("D    Bore boundary", loc="left")
    ax[3].legend(fontsize=9)
    ax[3].grid()
    save(fig, "stress")
    fig, ax = sheet(
        "05   /   Stress recovery and thickness",
        "A    Relative to finite-width fit        B    Same in-plane mesh, gross stress held at 10 MPa",
        1,
        2,
        h=4.7,
    )
    fig.subplots_adjust(bottom=0.18, top=0.73)
    for k, label, col in [
        ("crown_s11_MPa", "Extrapolated", TEAL),
        ("peak_ip_s11_MPa", "Max. integration point", RUST),
        ("edge_strain_MPa", "Edge strain × E", SLATE),
    ]:
        ax[0].plot(
            arcs,
            [100 * abs(r["ccx"][k] / (10 * C["finite_gross"]) - 1) for r in Q],
            "o-",
            label=label,
            color=col,
            ms=4,
        )
    ax[0].set(xscale="log", ylabel="Absolute difference (%)")
    ax[0].set_xticks(arcs, arcs)
    for t, col in zip(["0.1", "0.5", "1.0", "2.0"], [TEAL, SLATE, INK, RUST]):
        ax[1].plot(
            arcs[-4:],
            [(r["ccx"] if t == "1.0" else r["thickness"][t])["crown_s11_MPa"] for r in Q[-4:]],
            "o-",
            color=col,
            label=t + " mm",
        )
    ax[1].set(xscale="log", ylabel="CCX crown S11 (MPa)")
    ax[1].set_xticks(arcs[-4:], arcs[-4:])
    for a in ax:
        a.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
        a.grid()
        a.legend(loc="lower center", bbox_to_anchor=(0.5, 1), fontsize=8, ncol=2)
        a.set_xlabel("Edges per quadrant")
    save(fig, "diagnosis")
    fig, ax = sheet("cae-lanes    /    Open simulation workflow", "", 1, 4, w=16, h=4.9)
    fig.subplots_adjust(left=0.024, right=0.98, bottom=0.16, top=0.72, wspace=0.34)
    geom(ax[0])
    mesh(ax[1], 48)
    obj = mesh(ax[2], 384, "ccx")
    fig.colorbar(obj, ax=ax[2], fraction=0.055, pad=0.03)
    kt(ax[3])
    ax[3].set_xlabel("")
    for i, (a, title, desc) in enumerate(
        zip(
            ax,
            ["Parametric CAD", "Local Mesh Refinement", "FEA", "Verification"],
            [
                "Ø20 mm   /   300 × 100 mm",
                "Quadratic triangles",
                "S11 (MPa)   /   undeformed",
                "Gross Kt vs. edges per quadrant",
            ],
        )
    ):
        if i in (1, 2):
            a.axis("off")
        x = 0.123 + i * 0.25
        fig.text(x, 0.79, title, ha="center", weight="bold", fontsize=14, color=TEAL)
        fig.text(x, 0.055, desc, ha="center", fontsize=10)
        if i < 3:
            fig.text(x + 0.12, 0.79, "→", fontsize=17, color=SLATE)
    fig.text(
        0.96, 0.925, "build123d   /   Gmsh   /   CalculiX", ha="right", fontsize=13, color=SLATE
    )
    save(fig, "overview")


def frame(title, caption):
    fig = plt.figure(figsize=(9.6, 4.8), dpi=100)
    fig.text(0.055, 0.895, title, weight="bold", fontsize=18)
    fig.text(0.055, 0.811, caption, fontsize=11, color=SLATE)
    ax = fig.add_axes([0.10, 0.16, 0.83, 0.55])
    return fig, ax


def add(frames, fig, duration):
    fig.canvas.draw()
    im = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3]).quantize(
        192, dither=Image.Dither.NONE
    )
    frames.append((im, duration))
    plt.close(fig)


def gif(frames, name):
    images, durations = zip(*frames)
    images[0].save(
        PUBLIC / name,
        save_all=True,
        append_images=images[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )


def animate():
    frames = []
    for i in (1, 2, 3):
        fig, a = frame(
            "Cantilever   /   1 N downward",
            "Mesh detail at the clamp     •     span 1,000 mm     •     E = 210 GPa",
        )
        beam_mesh(a, i)
        add(frames, fig, 850)
    for t in np.linspace(0, 1, 29):
        alpha = (1 - np.cos(np.pi * t)) / 2
        fig, a = frame(
            "Displacement   /   linear static illustration",
            "Interpolated load     •     deformation ×100     •     40,960 elements     •     not a time history",
        )
        obj = beam_field(a, alpha)
        fig.colorbar(obj, ax=a, label="U3 (mm)", fraction=0.038)
        a.text(0.035, 0.13, f"{alpha:.2f} N", transform=a.transAxes, fontsize=16, color=TEAL)
        if t == 1:
            a.text(
                0.035,
                0.29,
                f"PASS    Tip mean  {B[-1]['tip_mean_mm']:.5f} mm    /    change  {100 * B[-1]['change']:.3f}%",
                transform=a.transAxes,
            )
        add(frames, fig, 2100 if t == 1 else 75)
    frames.extend([(im, 60) for im, _ in frames[-2:2:-2]])
    gif(frames, "beam.gif")
    frames = []
    for q in (False, True):
        fig, a = frame(
            "Central hole   /   uniaxial tension",
            "Parametric geometry    •    d/W = 0.20    •    10 MPa gross stress",
        )
        geom(a, q)
        add(frames, fig, 1400)
    for n in arcs:
        fig, a = frame(
            "Local refinement   /   Gmsh",
            f"{n} quadratic edges per quadrant     •     corner mesh near the bore",
        )
        mesh(a, n)
        add(frames, fig, 750)
    for k, label in [("ccx", "CalculiX")]:
        fig, a = frame(
            "Axial stress   /   " + label,
            "S11 (MPa)     •     undeformed coordinates     •     same CPS6 mesh and scale",
        )
        a.set_position([0.12, 0.16, 0.55, 0.58])
        obj = mesh(a, 384, k)
        fig.colorbar(obj, cax=fig.add_axes([0.64, 0.16, 0.02, 0.58]))
        fig.text(0.74, 0.47, f"Crown\n{P[-1][k]['crown_s11_MPa']:.3f} MPa", fontsize=15, color=TEAL)
        add(frames, fig, 1500)
    for i in range(1, len(P) + 1):
        fig, a = frame(
            "Verification   /   gross stress concentration",
            f"Kirsch  3.000     •     finite-width fit  {C['finite_gross']:.4f}     •     d/W = 0.20",
        )
        kt(a, i)
        if i == len(P):
            a.text(
                0.4,
                0.44,
                f"Fit deviation  {P[-1]['ccx']['finite_error'] * 100:.3f}%",
                transform=a.transAxes,
            )
        add(frames, fig, 2600 if i == len(P) else 380)
    gif(frames, "plate.gif")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--stills-only", action="store_true")
    args = parser.parse_args()
    if args.extract:
        extract(args.extract)
    D = np.load(PUBLIC / "fields.npz", allow_pickle=False)
    beam_report = read(PUBLIC / "beam-1N.json")
    assert beam_report["passed"]
    B = beam_report["levels"]
    L = read(PUBLIC / "audit.json")
    C = read(PUBLIC / "comparison.json")
    P = C["levels"]
    Q = read(PUBLIC / "diagnostics.json")
    arcs = [r["arc"] for r in P]
    ref = read("examples/calculix_cantilever/summary.json")["levels"][2]
    beam_plots()
    plate_plots()
    if not args.stills_only:
        animate()
