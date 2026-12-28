#!/usr/bin/env bash
# From source root, after installing the wheel. Avoid imports from the checkout.
set -euo pipefail
repo="$(pwd)"
run="$(mktemp -d)"
cp -r tests viewer_demo "$run/"
mkdir -p "$run/docs"
cp -r docs/review "$run/docs/"
mkdir -p "$run/examples"
cp -r examples/nastran_cantilever examples/bdf_cases examples/plate_hole "$run/examples/"
for example in nastran_buckling nastran_dynamics local_response; do
  mkdir -p "$run/examples/$example"
  cp "examples/$example/"*.py "$run/examples/$example/"
done
cp examples/local_response/Branch3D.java "$run/examples/local_response/"
cd "$run"
unset PYTHONPATH
export MPLBACKEND=Agg OMP_NUM_THREADS=1
command -v ccx
python -c 'import cae_lanes,build123d,gmsh,matplotlib; from cae_lanes.config import ccx_command; assert ccx_command(strict=True); print(cae_lanes.__file__)'
python -m unittest discover -s tests -v
python -m cae_lanes.calculix study --out demo_out/my-beam
python -m cae_lanes.calculix check --out demo_out/my-beam
python -m cae_lanes.plate study --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
python -m cae_lanes.calculix run --out '中文 space & (#)' --no-plot
python -m cae_lanes.plate study --out '孔边 space & (#)' --initial 24 --levels 3
if python -m cae_lanes.calculix run --out demo_out/my-beam; then exit 1; fi
if CAE_CCX_EXE="$run/missing" python -m cae_lanes.calculix run --out fake; then exit 1; fi
printf 'not an executable\n' > noexec
if CAE_CCX_EXE="$run/noexec" python -m cae_lanes.calculix run --out denied; then exit 1; fi
python "$repo/tools/beam_review.py" loads
python "$repo/tools/beam_review.py" loads --check
echo "OPEN-VERIFICATION-OK"
