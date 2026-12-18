# cae-lanes

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="docs/hero-mesh-results.zh.png" alt="cae-lanes 网格细化与仿真结果" width="780">
</p>

<h3 align="center">让 AI agent 驱动 COMSOL / Abaqus / Creo Parametric 的自动化车道</h3>

<p align="center">
Python + MCP —— 参数化 CAD、网格、求解命令构建、取数、3D 查看器、流程图。<br>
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

- **21 个 MCP 工具**，覆盖 COMSOL / Abaqus / Creo 真实接口：建模、求解命令、取数、网格、3D 查看器、流程图。
- **案例空间（Case Space）**：`cae-lanes-cases`（或 MCP 工具 `cae_cases`）列出内置可复现案例，并标注本机现在就能跑哪些。
- **第一个 PanaParaMesher 的 MCP 集成**（大连理工，LGPL）：gmsh 粗网格 → 并行细化——75 体整机 24,193 → 193,544 单元，1.6 秒。
- **护栏来自踩过的坑**：波数取错分支、A==1.0000 病态解、py2.7 语法、非 ASCII 路径静默失败、按日志文本而非退出码判定。
- **cae-lanes-doctor**：一条命令查 COMSOL/Abaqus/Creo/PanaPara/view3d 路径、可选依赖和外部命令。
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
```

---

## 文档

- [docs/GUIDE.md](docs/GUIDE.md) —— 车道详情 / 示例 / 配置 / MCP 工具表 / 前提 / 致谢
- [docs/MCP-CLIENTS.md](docs/MCP-CLIENTS.md) —— 接入 Claude Code / Codex / Cursor / Claude Desktop / DSH / WorkBuddy / 豆包
- [examples/](examples/) —— CAD、网格细化、COMSOL 声学、Abaqus 静力
- [PyPI](https://pypi.org/project/cae-lanes/)

License: MIT.

如果这个项目对你有用，点个 star 会让更多人看到它。
