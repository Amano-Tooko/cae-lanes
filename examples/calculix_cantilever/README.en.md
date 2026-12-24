# Solid cantilever · static bending

[中文](README.md) · [Install](../../README.md#start) · [Plots and audit](../../docs/review/REPORT.zh.md)

With Python 3.12, Matplotlib and ccx on PATH, run in the repository root. Every solve needs a new directory. Use `CAE_CCX_EXE` to select an executable. Windows can use WSL Ubuntu with the working drive mounted. If the Windows process cannot launch WSL, install and run inside Ubuntu.

```bash
python -m cae_lanes.calculix study --load 1 --out demo_out/beam-light
python -m cae_lanes.calculix check --out demo_out/beam-light
python -m cae_lanes.calculix study --out demo_out/beam-reference
python -m tools.beam_review demo_out/loads
python -m tools.beam_review demo_out/loads --check
```

The 1000 × 10 × 10 mm solid has E = 210000 MPa, ν = 0.3, a clamped x = 0 face and a total downward force P distributed equally among the tip nodes. Start at 10 × 1 × 1 C3D8I cells and double each dimension four times. Check the input, log, root RF3 and tip U3 in each level's DAT against summary.json. The end-face arithmetic mean is the convergence quantity. Compare the same node 1011 only on the original 40 × 4 × 4 mesh.

Use I = bh³/12 and small-slope [Euler–Bernoulli bending](https://en.wikipedia.org/wiki/Euler%E2%80%93Bernoulli_beam_theory) δ = −PL³/(3EI). The [1 N series](../../docs/review/beam-1N.json) ends at −1.901859 mm versus −1.904762 mm. Require |computed/reference − 1| ≤ 1% on the final mesh, force imbalance ≤ 0.1% and the last two |previous/current − 1| ≤ 0.3%. Local stress and energy require separate checks.

At 100 N the nominal clamp stress is 600 MPa and the linear tip travel approaches 19% of span. For a matched SOL 101 model only, set CAE_NASTRAN_REFERENCE to your own result_summary.json from make_evidence.py. Confirm units, loads and numbering before comparing U3. [Static dead-load reruns](../../docs/review/audit.json) give −189.428976 mm linear and −182.8632 mm with NLGEOM on 640 cells. The material model has no yield data. A mesh study cannot establish elastic safety.

![Beam](../../docs/review/beam.png)
