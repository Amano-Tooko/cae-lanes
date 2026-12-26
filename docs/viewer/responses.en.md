# Local response studies · 0.7.0

[中文](responses.md) · [Interactive study guide](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=en) · [Static viewer](README.en.md)

[Open the CalculiX beam and plate](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en) or run `cae-lanes-viewer` with the base package. Both replay open data without a solver. The public guide describes nine additional studies. Their fields come from benchmark directories you generate locally.

## 1 · Install

Use a fresh Python 3.12 environment and a WebGL 2 browser. The extra installs NumPy, Matplotlib and Pillow. Solver installations and licenses are separate.

```sh
python -m pip install "cae-lanes[responses]==0.7.0"
cae-lanes-response --help
```

## 2 · Open existing results

For the 3D case alone, run `cae-lanes-response --sbh ../sbh-run --port 8786` and open the [local section view](http://127.0.0.1:8786/response?case=sbh&lang=en). For all nine studies, pass seven folders. Omit unavailable studies. The two MSC Nastran folders must be supplied together.

```sh
cae-lanes-response --column ../column-run --dynamics ../dyn-run --explicit ../explicit-run --impact ../impact-run --duct ../duct-run --muffler ../muffler-run --sbh ../sbh-run --port 8786
```

| Study | URL case | Folder options | Inspect |
|---|---|---|---|
| MSC Nastran SOL 105 | buckling | --column and --dynamics | Change mesh or mode. Compare Euler loads. Linear buckling cannot predict physical collapse |
| SOL 103 | modal | Same pair | Frequencies and normalized modes with illustrative amplitude |
| SOL 108/111 | sweep | Same pair | Select frequency and compare phase and magnitude across direct and modal results |
| SOL 109/112 | pulse | Same pair | Scrub time and check peak displacement and decay |
| Abaqus/Explicit vibration | bar | --explicit | Compare axial motion and energy |
| Abaqus/Explicit contact | impact | --impact | Locate contact and separation. Compare impulse and momentum |
| COMSOL straight duct | duct | --duct | Check complex pressure against a plane wave. Display triangles reconnect samples |
| COMSOL 2D branch | muffler | --muffler | Link transmission loss and pressure. Extrusion is illustrative |
| COMSOL 3D sonic black hole | sbh | --sbh | Cut the tetrahedra. Compare phase, wall power and the unbaffled control |

Choose **Responses** at the printed loopback URL or append `/response?case=impact&lang=en`. Drag a curve to select the nearest actual sample. Space toggles playback. Frequency animation cycles phase. Use the displayed physical values for comparison. Checks exclude display magnification and interpolation. The 3D acoustic model assumes effective wall impedance. **Sampled peak frequencies and heights have not strictly converged.**

The command checks matching benchmark files before listening and never launches commercial solvers. Inspect missing files and logs if validation fails. It cannot import arbitrary ODB, F06 or MPH files. Use a trusted machine, keep the port private and retain your original folders and exports locally. Stop with Ctrl+C.

## Optional · Generate results locally

**These commands run real licensed solvers.** Run only the lines you need with new, short, writable ASCII paths outside the checkout. The first two use MSC Nastran with optional `CAE_NASTRAN_EXE`. The next two require Abaqus on PATH with its bundled odbAccess. The last three require COMSOL Pressure Acoustics, its JDK and `CAE_COMSOL_ROOT`. The 3D sweep includes several meshes and an unbaffled control.

```sh
python -m cae_lanes.nastran_buckling.column ../column-run --solve
python -m cae_lanes.nastran_dynamics.study ../dyn-run ../dyn-plots --solve
python -m cae_lanes.local_response.templates explicit ../explicit-run
python -m cae_lanes.local_response.impact ../impact-run
python -m cae_lanes.local_response.templates duct ../duct-run
python -m cae_lanes.local_response.silencer ../muffler-run
python -m cae_lanes.local_response.sbh ../sbh-run --solve
```

The commands use installed package names. From the Git repository root, replace the `cae_lanes.` prefix above with `examples.` and use `python -m examples.local_response.serve` with the same folder options. See [dynamics](../../examples/nastran_dynamics/README.md), [contact and the 2D branch](../../examples/local_response/IMPACT_AND_MUFFLER.md) and [3D acoustics](../../examples/local_response/SBH.md).
