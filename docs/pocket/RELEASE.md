# cae-lanes v0.8.0 · CAE Pocket Beta and Nastran workflows

[Browser trial](https://amano-tooko.github.io/cae-lanes/pocket/) · [APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.0/CAE-Pocket-beta.apk) · [SHA-256](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.0/CAE-Pocket-beta.apk.sha256) · [Guide](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.en.md) · [中文教程](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.md)

- Sketch or import DXF, select boundaries, refine a mesh and solve plane stress or small 3D solids offline. Probe real fields and export results. The app and trial use a Simplified Chinese UI.
- Pair an optional loopback workstation for Gmsh + CalculiX. Registered STEP models support multiple fixed and coupled faces, reference-point displacement and geometric nonlinearity. Direct client import is limited to STL for 3D.
- The [original viewer](https://amano-tooko.github.io/cae-lanes/) keeps its precomputed open benchmarks. The source now exposes 33 MCP tools. This GitHub release leaves PyPI and the MCP Registry at 0.7.0.

**手机端本地试算**　从草图或 DXF 开始，选边、加载、加密、求解，在同一工程查询位移和应力。支持二维平面应力与受限三维小变形静力。安卓应用可离线运行，网页版可直接试算。

**可选工作站**　STL 可在本地导入。STEP 通过工作站登记，使用 Gmsh 和 CalculiX 完成多面耦合、参考点位移与几何非线性试算。原有预计算查看器和 Python 工具保留。

**Nastran · Python / MCP**　Thanks to [@FU-789456123](https://github.com/FU-789456123) for [PR #3](https://github.com/Amano-Tooko/cae-lanes/pull/3). Create and inspect BDF decks, convert static models to transient or modal cases, and export available results. The new tools run on the computer. Solver execution requires a licensed MSC Nastran installation.

**静力、瞬态与模态**　电脑端新增四个 MCP 工具，支持 BDF 生成、检查和工况转换。复测涵盖 SOL 101 → SOL 400 → SOL 103 的输入文件转换和模拟求解器退出判定。未在本轮运行商业求解器，手机端暂未接入 Nastran。

**Checks / 实测**　Android 14 emulator, airplane mode. A 60 mm bar under 2000 N reproduced 0.003 mm elongation and 10 MPa axial stress. The asymmetric two-hole example stayed diagnostic despite agreement with CalculiX within the selected comparison tolerances. 模拟器验证不代表真机兼容性。独立对照、数值检查、网格收敛分别判断。未验证局部峰值或结构安全。

| Android Beta | Value |
| --- | --- |
| Package | `org.caelanes.pocket.beta` · `0.8.0-beta.1` (10) |
| Asset | `CAE-Pocket-beta.apk` · 812056 bytes |
| SHA-256 | `0a7e3ee99382da754f54000e9de742fcd328cbdc0aa8556a0bc24203287fe1c0` |
| Signing certificate SHA-256 | `1a4e3a60d880c74d48483cf45ae7a7f5cbd9078d4dce61230d240f2e0a92184e` |

API 26+ with a current WebView. Separate from earlier lab packages. Keep old drafts until exported. 与旧实验包独立安装，草稿互不共享。 [Build, verify and reproduce / 构建与复核](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/BUILD.md)
