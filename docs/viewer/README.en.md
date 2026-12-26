# cae-lanes Results

[中文](README.md) · [Live Demo](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en) · [Verification](verification.md)

[Browse the nine local studies](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=en) · [Setup, licensed solves and playback](responses.en.md). The instructions below cover the open static viewer. Use `cae-lanes-response` with your own verified benchmark directories for response studies.

Open index.html in the unpacked viewer_demo directory in a browser with WebGL 2 and DecompressionStream. Keep all files together. The static interface replays precomputed CalculiX results offline. Select EN in the top bar.

On GitHub Pages the first model loads before an anonymous request for the repository’s star count. The count is cached for six hours and omitted on failure. Local and file viewers never request it. Star opens GitHub in a new tab. Feedback links use issue templates with only the public case label or “Local viewer” in the title. Review your text before submitting.

The optional support message appears once after use. Close it with × to dismiss permanently for this origin. Clearing site data or changing ports resets localStorage. For recording, enable Recording under Feedback or add `?record=1` (or `&record=1` after other options). Focus and fullscreen also hide the message.

For local studies, run the following from **this source checkout**. Run `python -m pip install cae-lanes` and `cae-lanes-viewer` for standalone viewing. The viewer uses the Python standard library. Install ccx separately for solves and the existing plate extra for CAD and meshing.

```sh
python -m pip install -e ".[plate]"
python -m cae_lanes.viewer
# Optional isolated Quest runner with Node.js and installed Quest source dependencies
python -m cae_lanes.viewer --quest "/path/to/quest"
```

Open [the loopback service](http://127.0.0.1:8765). Use --demo to select a trusted static directory when launching outside this checkout. The 0.7.0 wheel includes both the viewer and all public study packets. Run cae-lanes-viewer from any directory after installing the local wheel. The two study buttons and Guided tour work offline. Keep the server private. The normal CLI and MCP paths never launch it.

- Orbit with left drag. Pan with right drag or Shift. Zoom with the wheel. Double-click to fit. Escape exits focus. Play cycles a static displacement scale. All readings remain unscaled.
- Click a face to inspect its nearest actual node and parent cell, or enter an ID. Hidden beam cells expose connectivity. Choose a field, palette and legend limits. Auto restores the nodal range.
- Scrub levels, hover or click a chart point. The X axis can be linear or logarithmic. Switch between change, response and reference error. The header covers the entire study. The sidebar tests the last two changes up to the selected level.
- For the plate, toggle the full reflected model and use Bore. Select a cell and open the IP table. It separates integration values, weighted element mean and unaveraged corner extrapolations. Stress shading uses extrapolated nodal means. Mirror copies retain original IDs. Statistics and exports refer to the source quarter. Gross and net Kt are listed separately.
- Export HD, transparent or mesh PNGs, a white chart, nodal CSV, JSON with the selected grid and study summary, or an HTML check report.
- New study previews dimensions only. Run a linear beam with 3–5 levels or a plate with 3–7 levels. Use positive loads in N for the beam and gross MPa for the plate. The plate requires 2 ≤ L/W ≤ 10 and 0.05 ≤ d/W ≤ 0.5. Failed acceptance remains inspectable. Cancelled results are excluded. One job runs at a time. Inspect ~/.cae-lanes/jobs for raw data and logs. The optional --quest switch runs an isolated test instance only. Reloading loses the browser job list. Cancel before closing the server. Verify WSL process exit separately after cancellation.
- Only the project’s C3D8I and CPS6 single-step workflows are covered. Beam stresses are absent from the source tables. The 100 N linear and NLGEOM comparison uses one grid and does not establish convergence or yield safety. The plate is a plane-stress surface. The static page has no generic result importer. The separate response viewer supports transient studies and 3D acoustic slicing on the specified benchmarks.

Rebuild with `python -m tools.viewer_build build/new-study build/new-demo` using a fresh study directory. Run `python -m unittest discover -s tests`. With Python Playwright and installed browsers, run `python tools/viewer_browser.py chrome msedge software`. See [external dependency terms](../../DEPENDENCIES.md).

## Existing Quest service and acceptance

Set QUEST_TOKEN through the process environment. Start `cae-lanes-viewer --quest-port 3110 --quest-ws /absolute/dedicated/workspace` with an existing trusted directory and the service's port. Select Quest for individual submissions. No Quest sources are required. This integration supports a shared local machine, loopback HTTP and Windows interpreter paths without spaces. It submits sequential Quick nodes, never replaces a plan, polls by node and job ID and records request IDs and receipts locally. Stop on approval prompts or lost responses and inspect the existing request before retrying. There is no automatic approval or job restoration.

An accepted solver exit, readable fields and a matching independent check do not establish convergence. Every required numerical check must pass before report delivery. A consistent but rejected run exposes diagnostic.json, fields and a non-deliverable diagnostic HTML export. Missing or corrupt data blocks both delivery and field packaging. Raw data is retained.
