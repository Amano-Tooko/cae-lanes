# cae-lanes

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg)](https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c)

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="docs/hero-mesh-results.zh.png" alt="cae-lanes 网格细化与仿真结果" width="780">
</p>

<h3 align="center">让 AI agent 驱动 COMSOL / Abaqus / Creo Parametric / MSC Nastran 的自动化车道</h3>

<p align="center">
Python + MCP —— 参数化 CAD、网格、求解命令构建、取数、Nastran 变形 GIF、3D 查看器、流程图。<br>
每条车道都在真实工程失败里滚过，踩过的坑都做成了内置护栏。
</p>

<p align="center">
  <a href="#亮点">亮点</a> &nbsp;·&nbsp;
  <a href="#车道">车道</a> &nbsp;·&nbsp;
  <a href="#示例">示例</a> &nbsp;·&nbsp;
  <a href="#最小示例不用装-comsolabaqus">最小示例</a> &nbsp;·&nbsp;
  <a href="https://pypi.org/project/cae-lanes/">PyPI</a>
</p>

<p align="center">
  <sub>
    <strong>简体中文</strong> ·
    <a href="README.md">English</a>
  </sub>
</p>

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/cae-lanes)](https://pypi.org/project/cae-lanes/)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![GitHub stars](https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social)](https://github.com/Amano-Tooko/cae-lanes/stargazers)
[![Release](https://img.shields.io/github/v/release/Amano-Tooko/cae-lanes)](https://github.com/Amano-Tooko/cae-lanes/releases)
[![Glama](https://glama.ai/mcp/servers/Amano-Tooko/cae-lanes/badges/score.svg)](https://glama.ai/mcp/servers/Amano-Tooko/cae-lanes)
[![Cae Lanes MCP on mcprush](https://mcprush.com/badge/cae-lanes-mcp/score.svg)](https://mcprush.com/to/cae-lanes-mcp?ref=badge)

---

## 亮点

- **25 个 MCP 工具**，覆盖 COMSOL / Abaqus / Creo / MSC Nastran 真实接口：建模、求解命令、取数、网格、变形 GIF、3D 查看器、流程图。
- **案例空间（Case Space）**：`cae-lanes-cases`（或 MCP 工具 `cae_cases`）列出内置可复现案例，并标注本机现在就能跑哪些。
- **MSC Nastran 车道（本机 2020 SP1 实测）**：求解命令、f06 文本判定（`FATAL` 优先于 `END OF JOB`）、pyNastran 读 OP2 位移/应力、经 nastran-gif-tool 出变形 GIF——1 m 钢悬臂梁（640 CHEXA）端部 189.44 mm，对照 Euler–Bernoulli 190.48 mm（−0.55%）。
- **第一个 PanaParaMesher 的 MCP 集成**（大连理工，LGPL）：gmsh 粗网格 → 并行细化——75 体整机 24,193 → 193,544 单元，1.6 秒。
- **护栏来自踩过的坑**：波数取错分支、A==1.0000 病态解、py2.7 语法、非 ASCII 路径静默失败、按日志文本而非退出码判定、Nastran f06 的 `FATAL` 藏在 `END OF JOB` 前面、静态单域 HDF5 自动合帧出 GIF。
- **cae-lanes-doctor**：一条命令查 COMSOL/Abaqus/Creo/Nastran/PanaPara/view3d 路径、可选依赖和外部命令。
- **3D 查看器**：`.odb` → 动画包、`.vtk/.vtu` 序列 → 动画，手机/浏览器看结果。
- **论文图**：TikZ 流程图 + mermaid 渲染。
- 纯 Python 工具（`k_comsol`、`health_check`）不装商业软件也能跑。

---

## 快速开始

```bash
pip install cae-lanes
cae-lanes-mcp      # MCP stdio 服务
cae-lanes-demo     # 离线演示（不需要 COMSOL / Abaqus）
cae-lanes-doctor   # 查本机缺什么
cae-lanes-cases    # 案例空间：本机现在能跑哪些

# MSC Nastran 车道（可选 extra；测试算例：examples/nastran_cantilever）
pip install "cae-lanes[nastran]"   # pyNastran（读 OP2）+ h5py
cae-lanes-nastran run --bdf examples/nastran_cantilever/beam.bdf --workdir out/beam
cae-lanes-nastran gif --bdf examples/nastran_cantilever/beam.bdf --h5 out/beam/beam.h5 --out out/beam/deform.gif
```

---

## 文档

- [docs/GUIDE.md](docs/GUIDE.md) —— 车道详情 / 示例 / 配置 / MCP 工具表 / 前提 / 致谢
- [docs/MCP-CLIENTS.md](docs/MCP-CLIENTS.md) —— 接入 Claude Code / Codex / Cursor / Claude Desktop / DSH / WorkBuddy / 豆包
- [examples/](examples/) —— CAD、网格细化、COMSOL 声学、Abaqus 静力、[MSC Nastran 悬臂梁](examples/nastran_cantilever/README.md)
- [PyPI](https://pypi.org/project/cae-lanes/)

License: MIT.

如果这个项目对你有用，点个 star 会让更多人看到它。
