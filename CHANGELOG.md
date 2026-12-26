# Changelog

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
