# cae-lanes

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="docs/hero-mesh-results.png" alt="cae-lanes: mesh refinement and FEA results" width="780">
</p>

<h3 align="center">Automation lanes for AI agents to drive COMSOL, Abaqus and Creo</h3>

<p align="center">
From Python and MCP — parametric CAD, meshing, solver command builders, result extraction, 3D viewer, diagrams.<br>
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
cae_lanes.comsol / comsol3d / abaqus / creo      ← guardrails inside
   │
   ├─ COMSOL:  Java templates → javac → comsolbatch (analytic-verified to 1e-9)
   ├─ Abaqus:  staged deck pipeline, py2.7 static checks, log-text judging
   └─ Creo:    creoson (J-Link async REST) → headless Creo, zero popups
```

## Highlights

- **21 MCP tools** over the real COMSOL / Abaqus / Creo interfaces: CAD, solve-command builders, result extraction, meshing, 3D viewer, diagrams.
- **Case Space**: `cae-lanes-cases` (or the `cae_cases` MCP tool) lists the built-in reproducible cases and which ones your machine can run right now.
- **First MCP integration of PanaParaMesher** (Dalian University of Technology, LGPL): gmsh coarse mesh → parallel refinement — 24,193 → 193,544 tets in 1.6 s on the 75-body model.
- **Guardrails from real failures**: wrong k branch, `A==1.0000` pathological solutions, py2.7 syntax checks, silent non-ASCII path failures, log-text judging instead of exit codes.
- **`cae-lanes-doctor`**: one command checks COMSOL / Abaqus / Creo / PanaPara / view3d paths, optional dependencies and external tools.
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
```

---

## Docs

- [docs/GUIDE.md](docs/GUIDE.md) — lanes, demo, configuration, MCP tool table, prerequisites, credits
- [docs/MCP-CLIENTS.md](docs/MCP-CLIENTS.md) — wire it into Claude Code / Codex / Cursor / Claude Desktop / DSH / WorkBuddy / Doubao
- [examples/](examples/) — CAD, mesh refinement, COMSOL acoustics, Abaqus static
- [PyPI](https://pypi.org/project/cae-lanes/)

License: MIT.

If this project is useful to you, a star helps others find it.
