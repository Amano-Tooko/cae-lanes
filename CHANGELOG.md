# Changelog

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
