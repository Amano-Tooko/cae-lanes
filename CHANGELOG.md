# Changelog

## 0.9.0 · CAE Pocket workstation and mobile mechanics

- Update Android Beta in place and pair on a trusted LAN. Download the matching Windows kit and try the public frame example.
- Add bounded 3D static, contact, TET10 and modal studies, the mobile workspace and on-demand web assets.
- Review the [release scope](docs/pocket/RELEASE.md) and [workstation setup](docs/pocket/WORKSTATION.md). Existing CLI, MCP and viewer entry points remain available.

## 0.8.1 · CAE Pocket in English and Chinese

- Start from a blank sketch, open an editable plate or get the Android Beta. Reopen saved projects separately. Switch languages without changing model inputs or results.
- The standalone site loads the studio on demand, checks the downloaded payload and offers a full offline copy. The project site keeps its original viewer and Pocket URLs.
- [Android Beta 0.8.1](docs/pocket/RELEASE.md) updates the signed v0.8.0 package in place. Back up important results first. The new one-time pairing protocol requires a matching [workstation](docs/pocket/DUAL.md) and private forwarding.
- Preserve local records on upgrade, flag damaged or conflicting data, and export a private backup. The two-hole replay remains diagnostic. Numerical thresholds are unchanged.
- This GitHub source and Android update leaves PyPI and the MCP Registry unchanged.

## 0.8.0 · GitHub source and Android Beta

- [CAE Pocket](docs/pocket/README.en.md) brings sketches, DXF outlines, boundary selections, refinement, offline plane stress and small 3D elastic solves to Android and the browser. Edit a model to retire the previous result. A failed convergence check keeps the fields available for diagnosis.
- An opt-in loopback workstation adds Gmsh and CalculiX volume solves. Registered STEP solids support multi-face rigid coupling, reference-point motion, local refinement and geometric nonlinearity. The public client imports STL directly.
- The [browser trial](https://amano-tooko.github.io/cae-lanes/pocket/) computes locally alongside the existing [replay viewer](https://amano-tooko.github.io/cae-lanes/). Pages deployment is manual. No Android runtime is added to Python. PyPI and MCP Registry stay on 0.7.0.
- [Beta package, scope and verification](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/RELEASE.md).

## 0.7.0

- Explore the two open CalculiX benchmarks on [Pages](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=en). The [interactive guide](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=en) explains nine additional local studies without loading solver results.
- Install `cae-lanes[responses]` and run `cae-lanes-response` to check and inspect your own benchmark outputs on loopback. The source entry point remains available. Solver installations, licenses and commercial results are excluded.
- Compare buckling modes, normal modes, direct and modal dynamics, explicit vibration, two-rod contact and three acoustic benchmarks. Inspect complex pressure on tetrahedral sections and transmission loss at sampled frequencies. Peak frequencies and heights have not strictly converged.
- Retain 29 MCP tools and a dependency-free base installation. The viewer now includes bilingual feedback and GitHub links. Only the public Pages site requests the anonymous star count.
- Remove historical project illustrations and commercial results from the release tree.

## 0.6.0

- Explore precomputed CalculiX fields in the [live viewer](https://amano-tooko.github.io/cae-lanes/) or run `cae-lanes-viewer` offline. Both studies ship in the wheel.
- Inspect meshes, displacements, plate stresses, integration points and convergence. Export plots, data and verification reports.
- Run new local studies directly or through authenticated Quest HTTP jobs. Numerical failures block formal reports and retain diagnostic fields when independently verified.
- The existing 29 MCP tools remain available without starting a graphics service.

## 0.5.0

- Add CalculiX command builders, result checks and MCP integration for two synthetic benchmarks. Reuse the MSC Nastran solid beam definition and plate_holes CAD template.
- Support local quadratic refinement in Gmsh 4 and 5. Compare DAT output on matched decks, including the seven-level hole audit.
- Record 1 N and 100 N linear and geometrically nonlinear controls. Keep the previous 100 N default for compatibility.
- Add open wheel regression, negative controls, reproducible figures, an optional isolated Quest plan and bilingual tutorials.
- Use the active Python interpreter for Abaqus postprocessing when CAE_PY3 is unset. Include the license for the bundled Mermaid asset.

Use CAE_NASTRAN_REFERENCE for an optional local SOL 101 result summary. [Review](docs/review/REPORT.zh.md) · [Release notes](docs/review/RELEASE.md)
