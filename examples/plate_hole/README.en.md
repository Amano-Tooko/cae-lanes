# Tension of a finite plate with a central through-hole

[中文](README.md) · [Install](../../README.md#start) · [Seven-level data](../../docs/review/diagnostics.json)

Run from the root with the plate extra and ccx on PATH. Use fresh output names.

```bash
python -m cae_lanes.plate study --out demo_out/hole-five
python -m cae_lanes.plate check --out demo_out/hole-five
python -m cae_lanes.plate study --levels 7 --out demo_out/audit/plate
python -m tools.plate_review demo_out/audit
```

The last command runs 12 additional thickness controls. For optional licensed replication, follow the [PowerShell loop](README.md#可选-abaqusstandard-对照) with source `demo_out/audit/plate`, target `demo_out/audit/abq` and counts 6,12,24,48,96,192,384. Run `python -m tools.plate_review demo_out/audit --compare` afterwards. Preserve all solver tables outside version control.

The plate_holes template generates a 300 × 100 × 1 mm STEP with a 20 mm central hole. E = 210000 MPa and ν = 0.3. Gmsh cuts the first quadrant, doubles curved quadratic edges per quarter-circle from 6 to 96 by default and grades toward a W/16 background target. Check positive Jacobians. CPS6 symmetry constraints fix U1 on x = 0 and U2 on y = 0. The free hole and top edge carry no traction. Apply 10 MPa in x on the right edge with consistent 1∶4∶1 forces per quadratic edge. Check −500 N total horizontal reaction.

At (0,10) mm hoop stress equals S11. Read DAT stresses. Average the three CalculiX layers using 5:8:5, then extrapolate three in-plane values to each incident corner and average incident predictions equally for both solvers. Keep maximum integration-point S11 separate. Use E times the tangential boundary strain as a cross-check.

[Kirsch](https://www.fracturemechanics.org/hole.html) gives 3 for an infinite plate. For q = d/W = 0.2, the [finite strip correlation](https://mechanics.ju.se/SolidMechanics/ShearStress.html) uses net stress P/[t(W−d)]. Divide Knet = 3 − 3.14q + 3.667q² − 1.527q³ by (1−q) for Kgross = 3.13308. End effects and thickness limit the comparison. Use |computed/reference − 1|. Require final deviation ≤ 1.5% from the correlation and ≤ 0.5% from the strain estimate, last two |previous/current − 1| ≤ 0.3%, force error < 0.1% and optional differences relative to Abaqus ≤ 0.5% at every level. CalculiX gives 3.159404 at 384. A plateau can include systematic bias.

![S11 and convergence](../../docs/review/stress.png)
