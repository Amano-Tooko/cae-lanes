# cae-lanes for Orca

Explore two **precomputed CalculiX** finite element studies in Orca's right sidebar. The WebGL 2 panel works offline with no Python, account, solver, Quest service or workspace access. Open **cae-lanes** (layers icon) and choose **中文** for Chinese.

![Stress concentration near a circular hole in a precomputed CalculiX plate study.](cover.webp)

## Install in Orca

Search **Settings → Plugins** for `amano-tooko.cae-lanes`. You can also install directly from the project catalog. In **Catalog sources**, add `https://github.com/Amano-Tooko/cae-lanes.git` with ref `main`, then find **cae-lanes** in Plugins.

With the Orca desktop app running, the equivalent CLI steps are below. Review each prompt and rerun that command with its own approval flag if you agree.

```sh
orca plugin catalog add Amano-Tooko/cae-lanes
orca plugin install amano-tooko.cae-lanes
```

Adding a catalog makes it a source for future updates. Use only sources you trust.

## Try it

- **Cantilever** — compare the 1 N deflection with the undeformed mesh. Choose L2, L3 and L5. The small change at L2 alone would miss the larger change at L3. Probe the tip to compare a single node with the mean of the entire free face.
- **Plate with hole** — zoom to the hole, enable Mesh and try 6 to 384 segments per quarter arc. Mirror toggles between the solved quarter and its symmetric reconstruction. Probe the crown to compare averaged S11 with the selected element's integration points.
- Click a mesh button or chart point. Drag to rotate, Shift-drag to pan and scroll to zoom. With the canvas focused, use the arrow keys, +/− and Home. Click the surface to sample a node on the frontmost face. The frame follows Orca's theme.
- Play varies **static displacement scale** only. Colors and measurements use unscaled results. The legend spans the plotted nodal range for the current field and mesh.

## What is checked

The panel recomputes the selected tip mean from nodal U3 or the crown stress from the nine integration points of each neighboring CPS6 element. It checks the catalog values before displaying results. The independent plate estimate uses the quadratic edge displacement gradient. Kt uses **gross** traction. The plotted reference includes the finite width correction. The infinite plate value is 3.

Mesh change must be at most 0.3% on two successive refinements. Additional checks include supports, force balance and agreement with the reference. Reactions, solver diagnostics and the other mesh levels on the chart come from the published summaries. A passing label concerns the selected benchmark level. This panel cannot certify a new solve.

For a new local study, configure the separate `cae-lanes-mcp` stdio server. Use `calculix_cmd` or `plate_cmd` to prepare a command, run it locally with the appropriate tools in a fresh output directory and use `calculix_check` or `plate_check` on the resulting files. The plugin never starts this workflow or reads local jobs.

## 中文使用说明

在 Orca 的 **设置 → 插件** 中搜索 `amano-tooko.cae-lanes`。也可以在插件的 **Catalog sources** 中添加 `https://github.com/Amano-Tooko/cae-lanes.git`，分支选择 `main`。确认来源和权限后再安装。目录会用于后续更新。

在 Orca 右侧栏打开 **cae-lanes**，点击 **中文**。内置公开 CalculiX 预计算数据，离线运行，不依赖 Quest、Python 或求解器。需要 WebGL 2 和浏览器原生 gzip 解压支持。

- **悬臂梁**采用 1 N 端载荷。依次点击 L2、L3、L5，观察前两级变化很小后误差如何变化。端面平均挠度与单个测点的位移含义不同。
- **开孔板**支持四分之一模型、镜像全板和孔边特写。孔顶应力由积分点外推后做节点平均，另用孔缘位移梯度复核。Kt 以毛截面应力为分母，参考线含有限板宽修正。
- 拖动旋转，Shift 加拖动平移，滚轮缩放。点击模型选点，点击曲线切换网格。动画仅演示静力位移放大，读数与场值未缩放。
- 连续两次网格变化均须小于等于 0.3%，另查约束、平衡及理论偏差。反力和求解诊断取自公开报告。新工况需在本机另行求解并复核原始文件。

0.1.1 版将网格与场量分列压缩，在本地重建规则梁网格，并从开孔板每个单元的 9 个积分点重新计算节点应力。全部 12 级网格仍可离线查看。

## Source and validation

The single-file entry embeds the public `viewer_demo/render.js`, five beam and seven plate mesh packets, and seven integration-point tables from cae-lanes 0.7.0. Version 0.1.1 stores the fields by component, rebuilds the regular beam mesh and recovers plate nodal stresses from the original nine integration points per element. See the offline decoder in `tools/orca_cae/codec.js`. Readable source and plugin-specific checks live in `tools/orca_cae/`. From the repository root run the following commands. The browser test uses Playwright and an installed Chrome.

```sh
python tools/orca_cae/build.py --check
python tools/orca_cae/check_fields.py
python tools/orca_cae/browser.py
orca plugin validate plugins/orca-cae-lanes --json
```

Run the builder without `--check` to regenerate the entry. The manifest targets Orca 1.4.246 or newer. Orca derives the community catalog key `amano-tooko.cae-lanes` from the repository owner and manifest ID. Local folder validation uses `local.cae-lanes`. MIT licensed.
