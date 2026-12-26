"""Fresh, self-contained SI benchmarks. No user model imports."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess

FREQ = list(range(100, 1001, 25))
L, H, SPEED, LOSS = .9, .12, 343., .02
E, RHO = 210e9, 7800.
PERIOD = 4 / math.sqrt(E / RHO)
BAR_N = (16, 32)


def duct(root):
    from cae_lanes.comsol import Comsol2D
    for size in (3, 2):
        folder = root / f"duct{size}"
        folder.mkdir()
        model = Comsol2D("StraightDuct", L, H, workdir=str(folder), srcdir=str(folder))
        result = model.material(c0=SPEED, eta=LOSS).freqs(FREQ).mesh(auto_size=size).run()
        print("Duct", size, result.rows, "samples", flush=True)


def bar(n):
    """Fixed-free axial motion, first eigenfunction as the initial velocity."""
    lines = ["*HEADING", "Unit bar in axial vibration", "*NODE, NSET=ALLN"]
    for i in range(n + 1):
        for j, (y, z) in enumerate(((0, 0), (.06, 0), (.06, .06), (0, .06))):
            lines.append(f"{4*i+j+1}, {i/n}, {y}, {z}")
    lines.append("*ELEMENT, TYPE=C3D8R, ELSET=BAR")
    for i in range(n):
        lines.append(", ".join(map(str, [i+1, *range(4*i+1, 4*i+9)])))
    lines += ["*NSET, NSET=BASE", "1,2,3,4", "*MATERIAL, NAME=LINEAR",
              "*DENSITY", f"{RHO},", "*ELASTIC", f"{E}, 0.",
              "*SOLID SECTION, ELSET=BAR, MATERIAL=LINEAR", ",",
              "*BOUNDARY", "BASE,1,1", "ALLN,2,3",
              "*INITIAL CONDITIONS, TYPE=VELOCITY"]
    for i in range(1, n + 1):
        for j in range(1, 5):
            lines.append(f"{4*i+j},1,{math.sin(math.pi*i/(2*n)):.12g}")
    lines += ["*STEP, NAME=VIBRATION, NLGEOM=NO", "*DYNAMIC, EXPLICIT",
              f", {2*PERIOD:.12g}", "*BULK VISCOSITY", "0.,0.",
              "*OUTPUT, FIELD, NUMBER INTERVAL=160", "*NODE OUTPUT", "U,V",
              "*OUTPUT, HISTORY, TIME INTERVAL=" + str(PERIOD/80), "*ENERGY OUTPUT",
              "ALLKE, ALLIE, ALLAE, ETOTAL", "*END STEP"]
    return "\n".join(lines) + "\n"


def explicit(root):
    exe = shutil.which("abaqus")
    if not exe:
        raise RuntimeError("Abaqus command unavailable")
    for n in BAR_N:
        folder = root / f"bar{n}"
        folder.mkdir()
        (folder/"bar.inp").write_text(bar(n), encoding="ascii")
        shutil.copyfile(Path(__file__).with_name("extract_odb.py"), folder/"extract.py")
        for name, args in (("solve", ["job=bar", "cpus=1", "interactive"]),
                           ("read", ["python", "extract.py"])):
            with (folder/(name+".log")).open("wb") as log:
                subprocess.run([exe, *args], cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                               timeout=300, check=True)
            if name == "solve" and "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" not in (
                    folder/"bar.sta").read_text(errors="replace"):
                raise RuntimeError("Explicit status failed")
        data = json.loads((folder/"fields.json").read_text())
        if len(data["cells"]) != n or not data["samples"] or not data["energy"]:
            raise RuntimeError("Incomplete ODB export")
        print("Explicit", n, "complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("solver", choices=("explicit", "duct"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    (explicit if args.solver == "explicit" else duct)(args.root.resolve())
