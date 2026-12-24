<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<h1 align="center">cae-lanes</h1>
<h3 align="center">面向 AI Agent 的工程仿真自动化与数值验证工具链。</h3>

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh.md">简体中文</a>
</p>
<p align="center">
  <a href="#start">快速开始</a> ·
  <a href="#examples">实测算例</a> ·
  <a href="docs/MCP-CLIENTS.md">MCP</a> ·
  <a href="docs/GUIDE.zh.md">使用指南</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/releases">版本记录</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/cae-lanes/"><img src="https://img.shields.io/pypi/v/cae-lanes?color=087f78" alt="PyPI"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml"><img alt="Open verification" src="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml/badge.svg"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-193655" alt="MIT"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/stargazers"><img src="https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social" alt="Stars"></a>
</p>

![CAD → Local mesh refinement → FEA → Verification](docs/review/overview.png)

给出几何尺寸、载荷和验收条件，让 Agent 在本地生成模型并求解。验收时重新读取输入文件、求解日志和原始数据，核对反力平衡、理论误差和网格收敛。**两个算例均无需商业软件许可。**

<a id="start"></a>
## 快速开始

建议在 Ubuntu 或 WSL Ubuntu 中使用 Python 3.12。在空目录中执行，每次求解指定新的输出目录。

```bash
sudo apt-get update
sudo apt-get install -y calculix-ccx python3-venv libglu1-mesa libxft2 libxrender1 libxcursor1 libxinerama1 libsm6
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install "cae-lanes[plate]==0.5.0"
python -m cae_lanes.calculix study --out demo_out/my-beam
python -m cae_lanes.calculix check --out demo_out/my-beam
python -m cae_lanes.plate study --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
```

默认梁保留 100 N 线性基准。要复现下图的 1 N 小挠度算例，运行 `python -m cae_lanes.calculix study --load 1 --out demo_out/light`.

<a id="examples"></a>
## 两个可复核的算例

### 01 · 悬臂梁到底弯了多少？

1 米长的梁施加 1 N 端力，40,960 个单元得到端面平均位移 **−1.901859 mm**，与 Euler–Bernoulli 理论相差 **0.1524%**。动画按线性静力解插值，变形放大 100 倍。载荷增至 100 N 时，在 640 单元网格上开启几何非线性，挠度降低 3.47%。

![Cantilever · U3 (mm)](docs/review/beam.gif)

[复现步骤](examples/calculix_cantilever/README.md) · [误差曲线](docs/review/curves.png) · [计算数据](docs/review/beam-1N.json)

### 02 · 圆孔会把应力放大多少？

从参数化 STEP 板开始，逐级加密孔边网格。默认求解五级，扩展到七级后，每象限孔弧划分 384 段，按毛截面应力计算的 **Kt = 3.1594**，与有限宽度经验拟合值相差 **0.84%**。

![Plate · S11 (MPa)](docs/review/plate.gif)

[复现步骤](examples/plate_hole/README.md) · [应力云图](docs/review/stress.png) · [计算数据](docs/review/comparison.json)

---

## 接入 Agent

将 MCP 客户端的 stdio 命令设为安装环境中的 `cae-lanes-mcp`。用 `calculix_cmd` 或 `plate_cmd` 生成命令，在本地执行后，再用 `calculix_check` 或 `plate_check` 复核同一输出目录。

| 工具 | 能力 |
|---|---|
| build123d · Gmsh · CalculiX | 参数化建模、局部加密、静力求解、绘图、数值验收 |
| COMSOL · Abaqus · MSC Nastran | 生成求解命令，按求解器检查日志或读取结果 |
| Creo · PanaParaMesher | 参数化 CAD 与并行四面体细化 |
| view3d · Mermaid · TikZ | 结果查看与流程图 |

使用 `cae-lanes-doctor` 检查环境，`cae-lanes-cases` 查看算例，`cae-lanes-demo` 运行离线演示。

[客户端配置](docs/MCP-CLIENTS.md) · [Quest 可选工作流](examples/quest_plate/README.md) · [技术报告](docs/review/REPORT.zh.md) · [更新日志](CHANGELOG.md)

项目原创代码采用 [MIT](LICENSE)。外部工具各自适用其许可，开孔板通过 Python API 调用 Gmsh。再分发或部署服务前请查看[依赖许可](DEPENDENCIES.md)。商业软件需另行授权。

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg)](https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c)
