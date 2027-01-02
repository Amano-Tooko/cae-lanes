# CAE Pocket 0.9.0 Beta

[在线试算](https://caepocket.cn/) · [下载 Android](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk) · [下载电脑工作站](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-workstation.zip) · [安装步骤及示例](https://github.com/Amano-Tooko/cae-lanes/blob/v0.9.0/docs/pocket/WORKSTATION.md)

## 先在本机试算

网页和 Android 都可以从空白开始建模，也可以打开示例。开孔板示例把拉应力从 10 改成 5 MPa，对同一网格重新计算，孔顶应力应从约 31.53 降至 15.76 MPa。三维轴拉示例端面位移约为 0.003 mm。双孔板为预计算回放。

- 工程台提供中英切换、画布选取、侧栏与对象操作。独立站在需要时加载三维资源。
- 本机三维新增受限多面静力、平面双件粘结或无摩擦接触、单件直边 TET10 和模态。分别检查载荷、网格与收敛状态。未收敛结果只用于诊断。
- Android 可在可信局域网内扫码连接自己的电脑。需要另备 Windows x64、Python 3.11–3.13 和实际使用的求解器。先读安装指南，再运行 install.cmd。

## 结果查看 / Results

支持分场输出的工作站任务可切换连续或 12 级色谱、静力合位移、归一化振型与指定截面点的 S11。振型显示相对振幅，不表示实际位移。

Supported workstation jobs include depth-tested contours, signed components, static displacement magnitude in mm and normalized mode amplitudes. Warnings and diagnostic failures remain visible.

## 公开桁架演练

安装自己的 Abaqus 2022 并取得许可后，可运行 abaqus.cmd，从 Android 的工作站入口选择「授权静力 · 工作站」→「零件与装配」→「导入几何 · Orbit.orbit」。修改壳层和斜杆尺寸，选择轴向 4 段，定位约束重叠并检查固定安装点方案，再查看差异。可在电脑拒绝申请来测试流程。批准会实际运行求解，原始结果留在电脑。

该示例采用公开生成的参数化装配。受支持的 STEP、网格 INP 和受限的自包含分析输入各有不同的编辑范围。[多件几何](GEOMETRY28.md)支持划分和受限梁壳研究。旧版原生副本入口仍限前处理与导出。软件不含私人模型、商业许可、专用审批或历史分析场。视频中的私有工程全流程无法用下载包原样复现。

## 从旧版升级

先完成运行中的任务，导出重要数据。直接覆盖安装正式 [v0.8.1](https://github.com/Amano-Tooko/cae-lanes/releases/tag/v0.8.1) Android Beta，保留应用数据。请勿先卸载。工作站单独解压，重新配对。网页草稿保存在原浏览器和原站点。通过下方同名 .sha256 文件校验下载。

## English

[Open in English](https://caepocket.cn/?lang=en) · [Workstation setup](https://github.com/Amano-Tooko/cae-lanes/blob/v0.9.0/docs/pocket/WORKSTATION.md)

Run the editable plate or axial bar locally. Explore limited 3D statics, a bonded or frictionless planar interface, straight-sided TET10 and vibration modes. Review mesh convergence before interpreting results. The two-hole example is a replay.

Back up your projects and install the signed update over the official 0.8.1 app. Pair the matching workstation on a trusted LAN. Try the included Orbit.orbit frame, inspect the conflict and preview the support change. Approval starts a licensed commercial run on your own PC. The assembly workflow supports selected beam/shell studies. Legacy native copy editing remains export-only. Private demonstration files and special diagnostics are excluded.

## Verification scope

This release was checked with an Android 14 emulator upgrade from 0.8.1, local solves, an extracted workstation sample preflight, local pairing and revocation tests, and the browser trial. The sample preflight checks the input without starting a solver. No new commercial solve, physical phone or public relay test was performed for this release. No commercial license or cloud service is included. This GitHub release does not update PyPI or the MCP Registry.
