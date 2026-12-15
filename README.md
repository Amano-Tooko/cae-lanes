# cae-lanes

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![GitHub stars](https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social)](https://github.com/Amano-Tooko/cae-lanes/stargazers)

**Verified automation lanes for AI agents to drive COMSOL, Abaqus and Creo Parametric — from Python and MCP.**

Every lane in this library was battle-tested against real engineering failures (wrong wave-number branches, silently empty selections, meshes that "solve" garbage, jar file locks, GUI popups on every API call...). The result is not a wrapper around the vendors' APIs — it is **the subset of those APIs that actually works**, with the pitfalls turned into built-in guardrails.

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

## Lanes

| Module | What it drives | Highlight guardrails |
|---|---|---|
| `comsol` | 2D parametric acoustics, A/B wave decomposition, result-health checks | correct `k` branch per COMSOL convention, `A==1.0000` pathological-solution detection, ≤20 numbers per stdout line |
| `comsol3d` | 3D straight/stepped ducts, `EvalGlobal` result extraction, STL geometry import | `run("wp1")` before Extrude, `dom3d` assertion, `java_import_geom()` (STL works without the CAD Import module) |
| `abaqus` | gen → run → extract → analyze command building | rc-is-not-truth log judging, py2.7 `flush=`/non-GBK static checks, disk quota guard |
| `creo` | creoson REST client: open / set-dims / regenerate / mass-props / export STEP+PDF, plus OTK tools | 31-char name check, filename/dirname split, headless `-g:no_graphics` (zero popups), `otk-api` signature lookup without javap, `kill` for the jar-lock zombie loop |
| `builder` | build123d/OCCT parametric modeling: boxes-between, side holes, counter-bores, slot arrays, volume assertions, STEP+STL dual export | `export_stl` **silently fails on non-ASCII paths** (returns False, no file) — handled via ASCII temp + rename |
| `panamesh` | **PanaParaMesher (DUT, LGPL)** parallel tetrahedral refinement: METIS partition + MS-MPI h-refinement → partitioned .inp, no merge step | ASCII-only workspace guard, ×8^n element-count check (±5%), plan/run/convert modes |

## Demo

![2D acoustic field](examples/acoustic_2d/field_panel6_db.png)

COMSOL 2D thermoviscous acoustics (`ThermoacousticsSinglePhysics`) on a duct cross-section: |p| field (dB re 1 Pa), h = 1.84 mm and 50 mm, at 700 / 900 / 1200 Hz. More in [examples/acoustic_2d](examples/acoustic_2d/README.md).

The 3D CAD model in this study is parametric build123d geometry built with the `builder` lane:

![3D CAD model](examples/cad_3d/model_preview.png)

More in [examples/cad_3d](examples/cad_3d/README.md).

Also viewable in the remote 3D viewer (`view3d`):

![view3d viewer](examples/cad_3d/view3d_viewer.jpg)

Abaqus static check of the simplified bracket (B21 beam frame, 30 N lateral):

![Abaqus bracket](examples/abaqus_bracket/bracket_abaqus.png)

More in [examples/abaqus_bracket](examples/abaqus_bracket/README.md).

Mesh pipeline: gmsh coarse tetra (75 bodies → 9,688 nodes / 24,193 C3D4, 4.1 s) → PanaParaMesher (DUT) ×1 → 4 partitions, 193,544 elements, 0.0% deviation (1.6 s).

![Mesh refinement (coarse vs ×1)](examples/mesh_refine/mesh_coarse_vs_refined.png)

## Quick start

```bash
pip install -e .               # or: pip install creopyson   (creo lane needs requests)
# config: edit cae_lanes/config.py or set CAE_* env vars

cae-lanes-mcp                  # MCP stdio server (console entry point)
cd cae_lanes
python creo.py smoke           # CREO-SMOKE-DONE
python comsol.py --name demo --L 0.75 --H 0.15 --freqs 150,450,900
```

Every CLI ends with an ASCII judge keyword (`CREO-SMOKE-DONE`, `SIMLIB_*_DONE`, ...) — designed for queue/CI lanes that judge by log text, not exit codes.

## MCP server (stdio, zero dependencies)

`cae_lanes/mcp_server.py` exposes 20 tools. Heavy jobs are never executed in-process — the tools **build the command + judge keyword** and hand it to your job queue. The `view3d_*` tools are the exception: they only copy files into a watched inbox (`D:\view3d\inbox` by default, override with `CAE_VIEW3D_ROOT`) and report status, so any AI session can push simulation results to a phone-viewable 3D viewer (`.odb` → playable animation pack, `.stp/.step` → STL, `.vtk/.vtu` frame sequences → animation, `.bdf/.nas` → STL mesh).

| Tool | What it does |
|---|---|
| `cad_build` | build123d parametric CAD templates: `abh_duct`, `plate_holes`, `flange_duct` (one call = one STP part) |
| `comsol_k` | COMSOL-consistent wavenumber (correct branch; conjugate-branch accident guard) |
| `comsol_read_csv` | parse a COMSOL Data-export CSV (2 param cols + 4 cols per frequency) |
| `comsol_solve_cmd` | build the queue command for a 2D COMSOL solve (command + judge keyword) |
| `comsol_eval_snippet` | Java `EvalGlobal` snippet for result extraction (≤20 numbers per stdout line) |
| `comsol_eig` | thermoacoustic eigenvalue → f / decay / Q |
| `comsol_health` | result health check: `A==1.0000` pathological solution, negative `|S11|`, mesh tier, … |
| `creo_cmd` | Creo ops via creoson: ensure / smoke / open / export-step / params-set / dims-set / mass |
| `creo_status` | is creoson (9056) / Creo alive? |
| `abaqus_check` | Python-2.7 static check for extract scripts (`flush=`, non-ASCII print) |
| `abaqus_disk` | free-space guard for the Abaqus run root |
| `abaqus_cmd` | gen / run / extract / analyze four-stage command builder |
| `view3d_drop` | push a result to the 3D viewer inbox (.odb/.stp/.vtk/…) |
| `view3d_list` | viewer status: in-flight conversions, stored models, URLs |
| `view3d_clean` | remove a viewer entry (models + inbox + provenance) |
| `mesh_refine` | PanaParaMesher parallel tetra refinement (plan / run / convert) |
| `mesh_check` | count nodes/elements in .inp + ±5% expectation check |
| `judge_log` | log-text verdict (exit codes are not truth) |
| `tikz_flow` | TikZ flow diagrams for papers |
| `render_mermaid` | mermaid → PNG |

```json
{ "mcpServers": { "cae-lanes": { "command": "cae-lanes-mcp" } } }
```

(without installing the package: `{"command": "python", "args": ["cae_lanes/mcp_server.py"]}`)

## Prerequisites per lane

- **COMSOL**: local install (tested 6.4), Java toolchain ships with it. STL import is free; STEP import needs the CAD Import module (not assumed).
- **Abaqus**: Abaqus 2022-style command line; `abaqus python` is Python 2.7 — the static checker enforces that.
- **Creo**: Creo Parametric 2.0+ with the free J-Link component, plus [creoson](https://github.com/SimplifiedLogic/creoson) deployed locally (see `creo.py` docstrings).

## Why "lanes"?

Because "it works on my machine" is not a lane. Each lane here is: a verified path, a judge keyword, a smoke test, and a list of documented dead ends. If your agent drives CAE software, this library is the part of the manual that the vendor forgot to write.

## Credits / Acknowledgements

- **[PanaParaMesher](https://atomgit.com/yanhekaiyuan/parallel_tetmesh)** (`parallel_tetmesh`, also on [gitcode](https://gitcode.com/yongcae/parallelTetmesh)) — parallel tetrahedral mesh refinement by **Dalian University of Technology** (State Key Laboratory of Structural Analysis, Optimization and CAE Software for Industrial Equipment / Yanhe CAX open platform): MPI + METIS partitioning, boundary-node ID sync, no merge step; LGPL. Our `mesh_refine` MCP tool / `cae_lanes/panamesh.py` is an **integration wrapper** (`PanaPara.exe` / `ResultRead.exe`, plan/run/convert modes + guardrails) — the algorithm and the program are theirs.
  To our knowledge (2026-12) this is the first MCP integration of PanaParaMesher.

## Related

Pairs with **[dsh-quest](https://github.com/Amano-Tooko/dsh-quest)** — a task-lane service for AI agents (background jobs, machine-verified acceptance, receipts, auto-fix). Use it to carry the long COMSOL/Abaqus runs that cae-lanes builds, and to get a verdict back.

中文文档：[README.zh.md](README.zh.md)

License: MIT.
