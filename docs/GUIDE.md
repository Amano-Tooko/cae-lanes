# cae-lanes — full documentation

[CalculiX · CAD → FEA → Verification](../README.md) · [Review](review/REPORT.zh.md)

> 详细文档，正文见 [README](../README.md)。

## Lanes

| Module | What it drives | Highlight guardrails |
|---|---|---|
| `comsol` | 2D parametric acoustics, A/B wave decomposition, result-health checks | correct `k` branch per COMSOL convention, `A==1.0000` pathological-solution detection, ≤20 numbers per stdout line |
| `comsol3d` | 3D straight/stepped ducts, `EvalGlobal` result extraction, STL geometry import | `run("wp1")` before Extrude, `dom3d` assertion, `java_import_geom()` (STL works without the CAD Import module) |
| `abaqus` | gen → run → extract → analyze command building | rc-is-not-truth log judging, py2.7 `flush=`/non-GBK static checks, disk quota guard |
| `nastran` | MSC Nastran batch (tested 2020 SP1): SOL 101 cantilever, f06 judging, OP2 displacement/stress via pyNastran, NH5RDB → deformed GIF via `nastran-gif-tool` | `FATAL` beats `END OF JOB` in f06; OP2 needs `PARAM,POST,-2` and HDF5 on 2020 needs `MDLPRM,HDF5,2`; static single-domain HDF5 auto-framed (gif_tool only reads `DOMAIN_ID>=2`); pyNastran stdout silenced for MCP stdio |
| `creo` | creoson REST client: open / set-dims / regenerate / mass-props / export STEP+PDF, plus OTK tools | 31-char name check, filename/dirname split, headless `-g:no_graphics` (zero popups), `otk-api` signature lookup without javap, `kill` for the jar-lock zombie loop |
| `builder` | build123d/OCCT parametric modeling: boxes-between, side holes, counter-bores, slot arrays, volume assertions, STEP+STL dual export | `export_stl` **silently fails on non-ASCII paths** (returns False, no file) — handled via ASCII temp + rename |
| `panamesh` | **PanaParaMesher (LGPL)** parallel tetrahedral refinement: METIS partition + MS-MPI h-refinement → partitioned .inp, no merge step | ASCII-only workspace guard, ×8^n element-count check (±5%), plan/run/convert modes |

## Examples

- [Explore static results in your browser](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en). Inspect CalculiX deflection, plate stress and mesh convergence.
- [Local response viewer](viewer/responses.en.md) supports nine specific MSC Nastran, Abaqus/Explicit and COMSOL Pressure Acoustics studies. Generate results under your own license and link curves to geometry on loopback.
- [SOL 101 solid cantilever](../examples/nastran_cantilever/README.md) covers BDF, F06, OP2 and HDF5.

## Quick start

```bash
pip install cae-lanes          # or: pip install -e .  (from source)
# config: cae-lanes-doctor   (shows which CAE_* env vars to set)

cae-lanes-mcp                  # MCP stdio server (console entry point)
# CLI demos (run from a checkout: git clone ... && cd cae-lanes/cae_lanes)
python creo.py smoke           # CREO-SMOKE-DONE
python comsol.py --name demo --L 0.75 --H 0.15 --freqs 150,450,900
python -m cae_lanes.nastran run --bdf examples/nastran_cantilever/beam.bdf --workdir out/beam
python -m cae_lanes.nastran gif --bdf examples/nastran_cantilever/beam.bdf --h5 out/beam/beam.h5 --out out/beam/deform.gif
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
| `CAE_NASTRAN_ROOT` | MSC Nastran install root (derives `bin\nastran.exe`) | `D:\MSC.Software\MSC_Nastran\2020sp1` |
| `CAE_NASTRAN_EXE` | `nastran.exe` (default derived from `CAE_NASTRAN_ROOT`) | `<root>\bin\nastran.exe` |
| `CAE_NASTRAN_GIF_TOOL` | `nastran-gif-tool` directory (master branch, contains `gif_tool_v2.py`) | `D:\nastran-gif-tool` |
| `CAE_PYNASTRAN_SRC` | pyNastran source dir (sys.path fallback when not pip-installed) | `D:\pyNastran-main\pyNastran-main` |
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
| `cae-lanes[nastran]` | `pyNastran` (Python <3.13; PyPI pins numpy<2), `h5py` | `nastran` lane OP2 reader / HDF5 frames (on 3.13+ point `CAE_PYNASTRAN_SRC` at pyNastran source) |
| `cae-lanes[diagrams]` | `pymupdf`, `playwright` | `tikz_flow` PNG export (needs a TeX toolchain) / `render_mermaid` (needs Edge) |
| `cae-lanes[all]` | all of the above | |

## MCP server (stdio, zero dependencies)

`cae_lanes/mcp_server.py` exposes 33 tools from v0.9.0 source. Command builders hand jobs to your queue. `nastran_model` generates a deck by default. Setting `execute=true` launches a synchronous solve that consumes a local MSC Nastran license. The `view3d_*` tools are the exception: they only copy files into a watched inbox (`D:\view3d\inbox` by default, override with `CAE_VIEW3D_ROOT`) and report status, so any AI session can push simulation results to a phone-viewable 3D viewer (`.odb` → playable animation pack, `.stp/.step` → STL, `.vtk/.vtu` frame sequences → animation, `.bdf/.nas` → STL mesh).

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
| `nastran_cmd` | MSC Nastran run-command builder (CLI wrapper + raw `nastran.exe`, cwd, f06 verdict rules) |
| `nastran_check` | judge f06 text: `USER/SYSTEM FATAL MESSAGE` → failed; else `END OF JOB` → ok |
| `nastran_op2` | read OP2 displacements / peak stress (pyNastran; optional `node`) |
| `nastran_gif` | BDF + HDF5 → deformed GIF via `nastran-gif-tool` (single-domain static HDF5 auto-framed) |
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
- **Nastran**: MSC Nastran 2020 SP1 tested (Windows); `nastran.exe job.bdf` writes `.f06/.op2/.h5` into the cwd. For GIFs clone `nastran-gif-tool` branch **master** next to the checkout (default `D:\nastran-gif-tool`) and set `CAE_NASTRAN_GIF_TOOL`.
- **Creo**: Creo Parametric 2.0+ with the free J-Link component, plus [creoson](https://github.com/SimplifiedLogic/creoson) deployed locally (see `creo.py` docstrings).

## Why "lanes"?

Because "it works on my machine" is not a lane. Each lane here is: a verified path, a judge keyword, a smoke test, and a list of documented dead ends. If your agent drives CAE software, this library is the part of the manual that the vendor forgot to write.

## Credits / Acknowledgements

- **[PanaParaMesher](https://atomgit.com/yanhekaiyuan/parallel_tetmesh)** (`parallel_tetmesh`, also on [gitcode](https://gitcode.com/yongcae/parallelTetmesh)) — parallel tetrahedral mesh refinement by the Yanhe CAX open platform: MPI + METIS partitioning, boundary-node ID sync, no merge step; LGPL. Our `mesh_refine` MCP tool / `cae_lanes/panamesh.py` is an **integration wrapper** (`PanaPara.exe` / `ResultRead.exe`, plan/run/convert modes + guardrails) — the algorithm and the program are theirs.
  To our knowledge (2026-12) this is the first MCP integration of PanaParaMesher.

## Related

Pairs with **[dsh-quest](https://github.com/Amano-Tooko/dsh-quest)** — a task-lane service for AI agents (background jobs, machine-verified acceptance, receipts, auto-fix). Use it to carry the long COMSOL/Abaqus runs that cae-lanes builds, and to get a verdict back.

中文文档：[README.zh.md](https://github.com/Amano-Tooko/cae-lanes/blob/main/README.zh.md)

If this project is useful to you, a star helps others find it.

License: MIT.
