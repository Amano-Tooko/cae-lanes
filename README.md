<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<h1 align="center">cae-lanes</h1>
<h3 align="center">Engineering simulation and numerical verification for AI agents.</h3>
<p align="center">Build parametric models, generate meshes, run solvers and verify results.<br>Explore real finite element results directly in your browser.</p>
<p align="center"><a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/README.md">English</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/README.zh.md">简体中文</a></p>
<p align="center">
  <a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en"><b>Live Demo</b></a> ·
  <a href="#start">Quick Start</a> ·
  <a href="#responses">9 local studies</a> ·
  <a href="#examples">Examples</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/MCP-CLIENTS.md">MCP Setup</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/tree/main/plugins/orca-cae-lanes">Orca plugin</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.en.md">Documentation</a>
</p>
<p align="center">
  <a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en"><img alt="Live Demo" src="https://img.shields.io/badge/Live_Demo-Open_3D_viewer-007d73?style=for-the-badge"></a><br>
  <a href="https://pypi.org/project/cae-lanes/"><img src="https://img.shields.io/pypi/v/cae-lanes?color=087f78" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab" alt="Python 3.9+">
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-193655" alt="MIT"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml"><img alt="Open verification" src="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml/badge.svg"></a>
  <a href="https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Amano-Tooko%2Fcae-lanes/versions/latest"><img src="https://img.shields.io/badge/MCP-Registry-4355a1" alt="MCP Registry"></a>
  <a href="https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c"><img src="https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg" alt="TensorBlock MCP Index"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes"><img src="https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social" alt="Stars"></a>
</p>

[![cae-lanes · CalculiX · WebGL](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/media/readme.gif)](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en)

## Why use cae-lanes?

<table>
<tr><td width="50%" valign="top"><strong>Parametric models</strong><br>Change dimensions and material properties to regenerate models and input decks.</td><td width="50%" valign="top"><strong>Mesh refinement</strong><br>Refine the bore with Gmsh and see how each mesh changes the result.</td></tr>
<tr><td width="50%" valign="top"><strong>Solver automation</strong><br>Run CalculiX locally or build commands for licensed commercial tools.</td><td width="50%" valign="top"><strong>Numerical checks</strong><br>Check logs, constraints, reactions, theory and convergence. Keep failed runs for diagnosis.</td></tr>
<tr><td width="50%" valign="top"><strong>Interactive results</strong><br>Rotate a model, overlay mesh lines and probe nodes or plate integration points.</td><td width="50%" valign="top"><strong>Agent workflows</strong><br>Connect agents through Python and MCP. Optionally queue and verify jobs with Quest.</td></tr>
</table>

## Explore the live demo

Drag to rotate, click a face to probe it, or move the mesh slider. Guided tour walks through each study. The browser replays precomputed CalculiX results. Install locally to solve new cases.

<table>
<tr><td width="50%" valign="top"><strong>Cantilever under 1 N</strong><br><a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en"><img width="100%" alt="Cantilever under 1 N" src="https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/beam.png"></a><br>How far does the tip bend? Mean vertical displacement reaches <b>−1.901859 mm</b>.<br><a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en">Explore in 3D</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/calculix_cantilever/README.en.md">Reproduce locally</a></td><td width="50%" valign="top"><strong>Plate with a circular hole</strong><br><a href="https://amano-tooko.github.io/cae-lanes/?case=plate&lang=en"><img width="100%" alt="Plate with a circular hole" src="https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/plate.png"></a><br>Where does stress concentrate? S11 reaches <b>31.594 MPa</b> at the crown.<br><a href="https://amano-tooko.github.io/cae-lanes/?case=plate&lang=en">Explore in 3D</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/plate_hole/README.en.md">Reproduce locally</a></td></tr>
</table>

<a id="responses"></a>
## Nine local response studies

[Explore the interactive study guide](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=en) · [Generate results and launch the viewer](https://github.com/Amano-Tooko/cae-lanes/blob/v0.7.0/docs/viewer/responses.en.md)

The beam and plate are ready to explore on Pages and in the base install. For the nine studies below, generate benchmark outputs with licensed local software. The package supplies templates and checks. Commercial results and licenses stay outside the distribution.

| Local solver | Studies | What to inspect |
|---|---|---|
| MSC Nastran | ① SOL 105 buckling · ② SOL 103 normal modes | Euler critical load, mesh levels and normalized eigenvectors |
| MSC Nastran | ③ SOL 108/111 frequency response · ④ SOL 109/112 transient | Compare direct and modal results, pick a frequency or scrub the decay history |
| Abaqus/Explicit | ⑤ Axial vibration · ⑥ Two-rod contact | Frame displacements, energy, force and impulse |
| COMSOL Pressure Acoustics | ⑦ Straight duct · ⑧ 2D side branch · ⑨ 3D sonic black hole | Probe pressure, link sections to transmission loss and compare an unbaffled branch |

With an existing 3D branch study, run the following from its parent directory. Open the printed URL and choose **Responses**. The scan identifies discrete peaks. **Peak frequencies and heights have not strictly converged.**

~~~bash
python -m pip install "cae-lanes[responses]==0.7.0"
cae-lanes-response --sbh ./sbh-run --port 8786
~~~

<a id="start"></a>
## Quick start

**1 · [Open the demo](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=en)** — No account, key or installation required.

**2 · Install the local viewer**

~~~bash
python -m pip install cae-lanes==0.7.0
cae-lanes-viewer
~~~

Open the printed loopback URL. Both studies are included. Replay works without a solver.

**3 · Run and check the open benchmarks**

Use Python 3.12 in a fresh environment. Install CalculiX (ccx) separately. The plate extra installs build123d, Gmsh and plotting dependencies. Use new output directories each time.

~~~bash
# Ubuntu / WSL Ubuntu
sudo apt-get install -y calculix-ccx libglu1-mesa libxft2 libxrender1 libxcursor1 libxinerama1 libsm6
python -m pip install "cae-lanes[plate]==0.7.0"
python -m cae_lanes.calculix study --load 1 --out demo_out/beam
python -m cae_lanes.calculix check --out demo_out/beam
python -m cae_lanes.plate study --levels 7 --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
~~~

**4 · Connect an agent**

Use <code>cae-lanes-mcp</code> as the stdio command in Codex, DSH or another MCP client. Start with <code>cae_cases</code>. The server exposes 29 tools, including command builders and independent checks. [MCP](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/MCP-CLIENTS.md)

<a id="examples"></a>
## Benchmark results

| Study | Model | Checked result |
|---|---|---|
| Small-load beam | 1000 × 10 × 10 mm · E = 210 GPa · 1 N · 40,960 C3D8I | U3 = −1.901859 mm · Euler–Bernoulli = −1.904762 mm · error 0.1524% |
| Plate | 300 × 100 × 1 mm · Ø20 mm · 10 MPa · 384 edges per quadrant | Gross Kt = 3.1594 · finite-width fit = 3.13308 |
| Wide plate | 1200 × 400 × 1 mm · Ø20 mm | Gross Kt = 3.0146 · Kirsch = 3 |

The animation scales a static displacement field. The [100 N comparison](https://amano-tooko.github.io/cae-lanes/?case=nonlinear&lang=en) uses linear and geometrically nonlinear solutions on the same 640 cells. Crown S11 is extrapolated and averaged at the node. The largest integration-point S11 is 31.555 MPa. The finite-width fit is converted from net to gross nominal stress. These checks apply to these studies only.

[![Mesh convergence](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/review/curves.png)](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en)

[Numerical review](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/verification.md) · [Numerical summaries](https://github.com/Amano-Tooko/cae-lanes/tree/main/docs/review)

## Software support

| Tool | Scope and requirements |
|---|---|
| Web Viewer | Static replay or local viewer, browser with WebGL 2 |
| CalculiX | Open-source static solves and checks, local ccx required |
| Gmsh · build123d | Open-source plate mesh and parametric STEP, installed via the plate extra |
| Abaqus · COMSOL · MSC Nastran | Selected input, command, check or result interfaces. Local software and license required to solve. |
| Creo | Selected parametric operations via Creoson, licensed Creo required |
| Quest | Optional local background jobs and workflow management |

[Quest](https://github.com/Amano-Tooko/dsh-quest) · Model → mesh → solve → read → recheck → acceptance → report. Both examples work independently without Quest.

[MIT](https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE) · [Third-party terms](https://github.com/Amano-Tooko/cae-lanes/blob/main/DEPENDENCIES.md) · [Full guide](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/GUIDE.md) · [Changelog](https://github.com/Amano-Tooko/cae-lanes/blob/main/CHANGELOG.md) · [Releases](https://github.com/Amano-Tooko/cae-lanes/releases)
