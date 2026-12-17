# cae-lanes

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="examples/cad_3d/model_preview.png" alt="cae-lanes: parametric CAD model" width="700">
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

- **20 MCP tools** over the real COMSOL / Abaqus / Creo interfaces: CAD, solve-command builders, result extraction, meshing, 3D viewer, diagrams.
- **First MCP integration of PanaParaMesher** (Dalian University of Technology, LGPL): gmsh coarse mesh → parallel refinement — 24,193 → 193,544 tets in 1.6 s on the 75-body model.
- **Guardrails from real failures**: wrong k branch, `A==1.0000` pathological solutions, py2.7 syntax checks, silent non-ASCII path failures, log-text judging instead of exit codes.
- **`cae-lanes-doctor`**: one command checks COMSOL / Abaqus / Creo / PanaPara / view3d paths, optional dependencies and external tools.
- **3D viewer pipeline**: `.odb` → animation pack; `.vtk/.vtu` sequences → animation; results viewable on a phone/browser.
- **Diagrams for papers**: TikZ flow + mermaid rendering.
- Pure-Python helpers (`k_comsol`, `health_check`) run with no commercial software installed.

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

The pipeline in order: **CAD → mesh → two FEA runs → 3D viewer**. Every step below is produced by cae-lanes.

### 1. CAD — parametric model (`builder` lane)

![3D CAD model](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/cad_3d/model_preview.png)

The 3D model is parametric build123d geometry built with the `builder` lane. 中文：十字板框架整机，用 `builder` 车道的 build123d 参数化建模。More in [examples/cad_3d](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/cad_3d/README.md).

### 2. Mesh — gmsh coarse + PanaParaMesher refinement

gmsh coarse tetra (75 bodies → 9,688 nodes / 24,193 C3D4, 4.1 s) → PanaParaMesher (DUT) ×1 → 4 partitions, 193,544 elements, 0.0% deviation (1.6 s).

![Mesh refinement (coarse vs ×1)](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/mesh_refine/mesh_coarse_vs_refined.png)

中文：先用 gmsh 出粗网格，再用大连理工的 PanaParaMesher 并行细化 1 级。

### 3. FEA ① — COMSOL 2D thermoviscous acoustics

![2D acoustic field](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/acoustic_2d/field_panel6_db.png)

COMSOL 2D thermoviscous acoustics (`ThermoacousticsSinglePhysics`) on a duct cross-section: |p| field (dB re 1 Pa), h = 1.84 mm and 50 mm, at 700 / 900 / 1200 Hz. 中文：COMSOL 2D 热黏声学，管道截面的 |p| 场图。More in [examples/acoustic_2d](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/acoustic_2d/README.md).

### 4. FEA ② — Abaqus static (simplified bracket)

![Abaqus bracket](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/abaqus_bracket/bracket_abaqus.png)

Abaqus static check of the simplified bracket (B21 beam frame, 30 N lateral): U1max = 0.0723 mm, K ≈ 415 N/mm. 中文：Abaqus 静力，简化卡箍支架（B21 梁框架），横向 30 N。More in [examples/abaqus_bracket](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/abaqus_bracket/README.md).

### 5. 3D viewer — the model on your phone

![view3d viewer](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/cad_3d/view3d_viewer.jpg)

Screenshot from the remote 3D viewer (`view3d`). 中文：远程 3D 查看器里的同一台模型。

## Quick start

```bash
pip install cae-lanes          # or: pip install -e .  (from source)
# config: cae-lanes-doctor   (shows which CAE_* env vars to set)

cae-lanes-mcp                  # MCP stdio server (console entry point)
# CLI demos (run from a checkout: git clone ... && cd cae-lanes/cae_lanes)
python creo.py smoke           # CREO-SMOKE-DONE
python comsol.py --name demo --L 0.75 --H 0.15 --freqs 150,450,900
```

Every CLI ends with an ASCII judge keyword (`CREO-SMOKE-DONE`, `SIMLIB_*_DONE`, ...) — designed for queue/CI lanes that judge by log text, not exit codes.

## Minimal example (no COMSOL/Abaqus needed)

Two helpers are pure Python, so they run right after `pip install cae-lanes`:

```python
from cae_lanes.comsol import k_comsol, health_check
print(k_comsol(700))
# -> (12.90371047389089-0.6451855236945445j)
print(health_check(3, [1, 2, 3], A=[0.1, 0.2, 1.0]))
# -> ('SUSPECT', ['A[2]=1.0000 恰为 1.0000 ⇒ 病态解, 该档作废'])
```

`health_check` is one of the guardrails: it flags the "A == 1.0000" pathological case before you trust the numbers.
The heavy lanes need the real software (COMSOL, Abaqus, Creo — see Prerequisites per lane). Without them you can
still use `comsol_k`, `comsol_health`, `judge_log`, `mesh_check`, the diagram tools and the viewer tools.

Or run the built-in offline demo (wavenumbers, a PASS/SUSPECT health check, eigenvalues, the tool list):

```bash
cae-lanes-demo
```

## Configuration

All paths live in `cae_lanes/config.py` and can be overridden with environment variables (`CAE_*`).
After installing, run `cae-lanes-doctor` to see which tools are usable on your machine and which variable to set:

```bash
cae-lanes-doctor
```

| Env var | What it sets | Default (author's Windows layout) |
|---|---|---|
| `CAE_COMSOL_ROOT` | COMSOL install root (derives `bin/win64/comsolbatch.exe` and the bundled `javac`) | `D:\COMSOL64\Multiphysics` |
| `CAE_COMSOL_WORKDIR` | COMSOL working directory | `D:\comsol_work` |
| `CAE_ABAQUS_WS` | Abaqus workspace root (runners / decks) | *(empty)* |
| `CAE_ABAQUS_RUN` | Abaqus run root (where `.odb` files land; needs a big disk) | `D:\temp\abaqus_batch` |
| `CAE_PY3` | Python 3 interpreter used for analysis-side scripts | `D:\python\python.exe` |
| `CAE_TORCH_PY3` | Python 3 with torch (optional) | *(empty)* |
| `CAE_CREO_ROOT` | Creo install root | `D:\PTC\Creo 12.4.0.0` |
| `CAE_CREO_EXE` | Creo executable (default derived from `CAE_CREO_ROOT`) | `<root>\Parametric\bin\parametric.exe` |
| `CAE_CREOSON_DIR` | creoson directory | `~/dsh-plugins/creoson` |
| `CAE_CREOSON_PORT` | creoson port | `9056` |
| `CAE_VIEW3D_ROOT` | view3d viewer root | `D:\view3d` |
| `CAE_VIEW3D_PORT` | view3d viewer port | `8178` |
| `CAE_PANA_ROOT` | PanaParaMesher (`parallel_tetmesh`) root | `D:\parallel_tetmesh\parallel_tetmesh` |
| `CAE_PANA_MPIEXEC` | MPI launcher (must be on PATH) | `mpiexec` |
| `CAE_PANA_WORK` | PanaPara scratch root (must be ASCII) | `D:\panamesh` |

If a path is wrong the lane cannot find its executable — run `cae-lanes-doctor` to see which variable to set.
The pure-Python helpers (`comsol_k`, `comsol_health`, `judge_log`, `mesh_check`) need no paths at all.

### Optional extras

The base install is dependency-free. Install only the extras you use:

| Extra | Installs | Enables |
|---|---|---|
| `cae-lanes[cad]` | `build123d` | `builder` lane / `cad_build` MCP tool (OpenCASCADE parametric CAD) |
| `cae-lanes[creo]` | `creopyson` | `creo` lane |
| `cae-lanes[diagrams]` | `pymupdf`, `playwright` | `tikz_flow` PNG export (needs a TeX toolchain) / `render_mermaid` (needs Edge) |
| `cae-lanes[all]` | all of the above | |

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

中文文档：[README.zh.md](https://github.com/Amano-Tooko/cae-lanes/blob/main/README.zh.md)

If this project is useful to you, a star helps others find it.

License: MIT.
