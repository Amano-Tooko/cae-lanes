# CAE Pocket sources

[中文教程](../../docs/pocket/README.md) · [English guide](../../docs/pocket/README.en.md) · [Build and test](../../docs/pocket/BUILD.md)

- `fem/` contains the symmetric plate study, worker, checks and opt-in desktop transport.
- [free/](free/README.md) implements full-domain sketches, selected boundary conditions, DXF, the band solver and solid geometry.
- [solid/](solid/README.md) contains the local tetrahedral solver, reference-point study, trusted STEP registration and optional Gmsh + CalculiX worker.
- [android/](android/README.md) hosts bundled resources in Android WebView. `pages.py` builds the calculator and stages only allowlisted replay assets.
- `a/`, `b/` and `c/` are companion sketch editors. `build.py` produces the local editor needed by `desktop.py`. The latter only binds loopback on explicit invocation.

Generated models, checks and app artifacts belong under the ignored `build/` tree. Never publish this directory wholesale.
