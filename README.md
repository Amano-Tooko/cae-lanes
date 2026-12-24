<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<h1 align="center">cae-lanes</h1>
<h3 align="center">Engineering simulation automation and numerical verification for AI agents.</h3>

<p align="center">
  <a href="README.md">English</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/README.zh.md">简体中文</a>
</p>
<p align="center">
  <a href="#start">Quick start</a> ·
  <a href="#examples">Examples</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/MCP-CLIENTS.md">MCP</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/GUIDE.md">Guide</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/releases">Releases</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/cae-lanes/"><img src="https://img.shields.io/pypi/v/cae-lanes?color=087f78" alt="PyPI"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml"><img alt="Open verification" src="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml/badge.svg"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-193655" alt="MIT"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/stargazers"><img src="https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social" alt="Stars"></a>
</p>

![CAD → Local mesh refinement → FEA → Verification](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/v0.5.0/docs/review/overview.png)

Give an agent the geometry, loads and acceptance criteria. Run the solver locally, then check the input deck, solver log and raw output before accepting a result. **Both examples run without a commercial license.**

<a id="start"></a>
## Quick start

Ubuntu or WSL Ubuntu · Python 3.12 recommended. Run in an empty directory. Use a fresh output path for every study.

```bash
sudo apt-get update
sudo apt-get install -y calculix-ccx python3-venv libglu1-mesa libxft2 libxrender1 libxcursor1 libxinerama1 libsm6
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install "cae-lanes[plate]==0.5.0"
python -m cae_lanes.calculix study --out demo_out/my-beam
python -m cae_lanes.calculix check --out demo_out/my-beam
python -m cae_lanes.plate study --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
```

The default beam uses the original 100 N linear benchmark. For the 1 N example below, run `python -m cae_lanes.calculix study --load 1 --out demo_out/light`.

<a id="examples"></a>
## Two checks you can reproduce

### 01 · How far does a cantilever bend?

A 1 N load on a 1 m beam gives **−1.901859 mm** mean tip displacement on 40,960 elements, **0.1524%** from Euler–Bernoulli theory. The animation scales the static solution by 100×. At 100 N, enabling geometric nonlinearity reduces deflection by 3.47% on the 640-element mesh.

![Cantilever · U3 (mm)](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/v0.5.0/docs/review/beam.gif)

[Reproduce](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/examples/calculix_cantilever/README.en.md) · [Error curves](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/v0.5.0/docs/review/curves.png) · [Numerical data](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/review/beam-1N.json)

### 02 · How much does a hole amplify stress?

Start with a parametric STEP plate and refine the hole boundary. The extended seven-level run gives **Kt = 3.1594** at 384 edges per quadrant, **0.84%** from the finite-width fit on gross stress. The default study uses five levels.

![Plate · S11 (MPa)](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/v0.5.0/docs/review/plate.gif)

[Reproduce](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/examples/plate_hole/README.en.md) · [Stress field](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/v0.5.0/docs/review/stress.png) · [Numerical data](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/review/comparison.json)

---

## Connect your agent

Set the MCP stdio command to `cae-lanes-mcp` in the installed environment. The command builders return an argument list. After local execution, call `calculix_check` or `plate_check` on the same directory.

| Tool | Scope |
|---|---|
| build123d · Gmsh · CalculiX | STEP, local mesh refinement, static analysis, plots and numerical checks |
| COMSOL · Abaqus · MSC Nastran | Command builders and solver-specific checks or result readers |
| Creo · PanaParaMesher | Parametric CAD and parallel tetrahedral refinement |
| view3d · Mermaid · TikZ | Result viewing and diagrams |

Run `cae-lanes-doctor` to inspect your setup, `cae-lanes-cases` to list examples or `cae-lanes-demo` for an offline demo.

[Client setup](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/MCP-CLIENTS.md) · [Quest optional workflow](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/examples/quest_plate/README.md) · [Verification notes](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/docs/review/REPORT.zh.md) · [Changelog](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/CHANGELOG.md)

Project code is [MIT](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/LICENSE). External tools have their own terms. The optional plate workflow loads Gmsh through its Python API. See [dependency licenses](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/DEPENDENCIES.md) before redistribution or service deployment. Commercial tools require separate authorization.

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg)](https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c)
