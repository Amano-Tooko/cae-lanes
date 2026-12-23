# cae-lanes

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg)](https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c)

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="docs/hero-mesh-results.png" alt="cae-lanes: mesh refinement and FEA results" width="780">
</p>

<h3 align="center">Automation lanes for AI agents to drive COMSOL, Abaqus, Creo and MSC Nastran</h3>

<p align="center">
From Python and MCP — parametric CAD, meshing, solver command builders, result extraction, deformed-shape GIFs, 3D viewer, diagrams.<br>
Every lane was battle-tested against real engineering failures; the pitfalls are built-in guardrails.
</p>

<p align="center">
  <a href="#highlights">Highlights</a> &nbsp;·&nbsp;
  <a href="#lanes">Lanes</a> &nbsp;·&nbsp;
  <a href="#demo">Demo</a> &nbsp;·&nbsp;
  <a href="#quick-start">Quick start</a> &nbsp;·&nbsp;
  <a href="https://pypi.org/project/cae-lanes/">PyPI</a>
</p>

<p align="center">
  <sub>
    <strong>English</strong> ·
    <a href="README.zh.md">中文</a>
  </sub>
</p>

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/cae-lanes)](https://pypi.org/project/cae-lanes/)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![GitHub stars](https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social)](https://github.com/Amano-Tooko/cae-lanes/stargazers)
[![Release](https://img.shields.io/github/v/release/Amano-Tooko/cae-lanes)](https://github.com/Amano-Tooko/cae-lanes/releases)
[![Glama](https://glama.ai/mcp/servers/Amano-Tooko/cae-lanes/badges/score.svg)](https://glama.ai/mcp/servers/Amano-Tooko/cae-lanes)
[![Cae Lanes MCP on mcprush](https://mcprush.com/badge/cae-lanes-mcp/score.svg)](https://mcprush.com/to/cae-lanes-mcp?ref=badge)

---

```
your script / AI session
   │
   │  Python library + CLI (judge keywords for CI/queue lanes)
   ▼
cae_lanes.comsol / comsol3d / abaqus / creo / nastran   ← guardrails inside
   │
   ├─ COMSOL:  Java templates → javac → comsolbatch (analytic-verified to 1e-9)
   ├─ Abaqus:  staged deck pipeline, py2.7 static checks, log-text judging
   ├─ Nastran: MSC 2020 SP1 batch — f06 text judge, pyNastran OP2 reader, NH5RDB → deform GIF
   └─ Creo:    creoson (J-Link async REST) → headless Creo, zero popups
```

## Highlights

- **25 MCP tools** over the real COMSOL / Abaqus / Creo / MSC Nastran interfaces: CAD, solve-command builders, result extraction, meshing, deformed-shape GIFs, 3D viewer, diagrams.
- **Case Space**: `cae-lanes-cases` (or the `cae_cases` MCP tool) lists the built-in reproducible cases and which ones your machine can run right now.
- **MSC Nastran lane (tested on MSC Nastran 2020 SP1)**: run-command builder, f06 judging (`FATAL` beats `END OF JOB`), pyNastran OP2 displacement/stress reader, and deformed-shape GIF via `nastran-gif-tool` — a 1 m steel cantilever (640 CHEXA) gives 189.44 mm tip deflection vs 190.48 mm Euler–Bernoulli (−0.55%).
- **First MCP integration of PanaParaMesher** (Dalian University of Technology, LGPL): gmsh coarse mesh → parallel refinement — 24,193 → 193,544 tets in 1.6 s on the 75-body model.
- **Guardrails from real failures**: wrong k branch, `A==1.0000` pathological solutions, py2.7 syntax checks, silent non-ASCII path failures, log-text judging instead of exit codes, Nastran f06 `FATAL` hidden above `END OF JOB`, single-domain static HDF5 auto-framed for GIFs.
- **`cae-lanes-doctor`**: one command checks COMSOL / Abaqus / Creo / Nastran / PanaPara / view3d paths, optional dependencies and external tools.
- **3D viewer pipeline**: `.odb` → animation pack; `.vtk/.vtu` sequences → animation; results viewable on a phone/browser.
- **Diagrams for papers**: TikZ flow + mermaid rendering.
- Pure-Python helpers (`k_comsol`, `health_check`) run with no commercial software installed.

---

## Quick start

```bash
pip install cae-lanes
cae-lanes-mcp      # MCP stdio server
cae-lanes-demo     # offline demo (no COMSOL / Abaqus required)
cae-lanes-doctor   # check paths on this machine
cae-lanes-cases    # Case Space: what can run on this machine?

# MSC Nastran lane (optional extra; test case: examples/nastran_cantilever)
pip install "cae-lanes[nastran]"   # pyNastran (OP2 reader) + h5py
cae-lanes-nastran run --bdf examples/nastran_cantilever/beam.bdf --workdir out/beam
cae-lanes-nastran gif --bdf examples/nastran_cantilever/beam.bdf --h5 out/beam/beam.h5 --out out/beam/deform.gif
```

---

## Docs

- [docs/GUIDE.md](docs/GUIDE.md) — lanes, demo, configuration, MCP tool table, prerequisites, credits
- [docs/MCP-CLIENTS.md](docs/MCP-CLIENTS.md) — wire it into Claude Code / Codex / Cursor / Claude Desktop / DSH / WorkBuddy / Doubao
- [examples/](examples/) — CAD, mesh refinement, COMSOL acoustics, Abaqus static, [MSC Nastran cantilever](examples/nastran_cantilever/README.md)
- [PyPI](https://pypi.org/project/cae-lanes/)

License: MIT.

If this project is useful to you, a star helps others find it.
