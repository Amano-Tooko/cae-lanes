# cae-lanes

<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<p align="center">
  <img src="examples/cad_3d/model_preview.png" alt="cae-lanes 参数化 CAD 模型" width="700">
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

---

## 亮点

- **20 个 MCP 工具**，覆盖 COMSOL / Abaqus / Creo 真实接口：建模、求解命令、取数、网格、3D 查看器、流程图。
- **第一个 PanaParaMesher 的 MCP 集成**（大连理工，LGPL）：gmsh 粗网格 → 并行细化——75 体整机 24,193 → 193,544 单元，1.6 秒。
- **护栏来自踩过的坑**：波数取错分支、A==1.0000 病态解、py2.7 语法、非 ASCII 路径静默失败、按日志文本而非退出码判定。
- **cae-lanes-doctor**：一条命令查 COMSOL/Abaqus/Creo/PanaPara/view3d 路径、可选依赖和外部命令。
- **3D 查看器**：`.odb` → 动画包、`.vtk/.vtu` 序列 → 动画，手机/浏览器看结果。
- **论文图**：TikZ 流程图 + mermaid 渲染。
- 纯 Python 工具（`k_comsol`、`health_check`）不装商业软件也能跑。

## 车道

| 模块 | 驱动什么 | 亮点护栏 |
|---|---|---|
| `comsol` | 2D 参数化声学、A/B 波分解、结果健康检查 | COMSOL 约定的 `k` 分支；`A==1.0000` 病态解判定；stdout 每行 ≤20 个数 |
| `comsol3d` | 3D 直管/阶梯管、EvalGlobal 取数、STL 几何导入 | Extrude 前 `run("wp1")`；`dom3d` 断言；无 CAD Import 模块也能导入 STL |
| `abaqus` | gen → run → extract → analyze 四段命令构建 | 不信 rc 的信日志判定；py2.7 `flush=`/非 GBK 静态检查；磁盘配额护栏 |
| `creo` | creoson REST 客户端：open / set-dims / regenerate / mass-props / export STEP+PDF | 31 字符名检查；文件名/目录拆开；无头 `-g:no_graphics` 零弹窗；jar 锁僵尸进程清理 |
| `builder` | build123d/OCCT 参数化建模：boxes-between、侧孔、沉孔、槽阵列、体积断言、STEP+STL 双导出 | `export_stl` 遇非 ASCII 路径**静默失败**（返回 False 无文件）——用 ASCII 临时路径+改名兜住 |
| `panamesh` | **PanaParaMesher（大连理工，LGPL）** 并行四面体细化：METIS 分区 + MS-MPI h-refinement → 分区 .inp，无需合并 | 全 ASCII 工作区护栏；×8^n 单元数核对（±5%）；plan/run/convert 三模式 |

## 示例

流水线顺序：**建模 → 画网格 → 两个有限元分析 → 3D 查看器**。下面每一步都是 cae-lanes 产出的。

### 1. 建模 — 参数化 CAD（`builder` 车道）

![3D 模型](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/cad_3d/model_preview.png)

十字板框架整机，用 `builder` 车道的 build123d 参数化建模。详见 [examples/cad_3d](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/cad_3d/README.md)。

### 2. 画网格 — gmsh 粗网格 + PanaParaMesher 细化

gmsh 粗四面体（75 体 → 9688 节点 / 24193 个 C3D4，4.1 s）→ PanaParaMesher（大连理工）×1 → 4 分区，193544 单元，偏差 0.0%（1.6 s）。

![Mesh refinement (coarse vs ×1)](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/mesh_refine/mesh_coarse_vs_refined.png)

### 3. 有限元分析 ① — COMSOL 2D 热黏声学

![2D 声学场](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/acoustic_2d/field_panel6_db.png)

COMSOL 2D 热黏声学（`ThermoacousticsSinglePhysics`）算管道截面：|p| 场（dB re 1 Pa），h = 1.84 mm 与 50 mm，700 / 900 / 1200 Hz。详见 [examples/acoustic_2d](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/acoustic_2d/README.md)。

### 4. 有限元分析 ② — Abaqus 静力（简化支架）

![Abaqus 支架](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/abaqus_bracket/bracket_abaqus.png)

Abaqus 静力校核（B21 梁框架，横向 30 N）：U1max = 0.0723 mm，K ≈ 415 N/mm。详见 [examples/abaqus_bracket](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/abaqus_bracket/README.md)。

### 5. 3D 查看器 — 手机上转着看

![view3d viewer](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/cad_3d/view3d_viewer.jpg)

远程 3D 查看器（`view3d`）里的同一台模型。

## 快速开始

```bash
pip install cae-lanes          # 或: pip install -e .  （从源码）
# 配置：cae-lanes-doctor   （看该设哪些 CAE_* 环境变量）

cae-lanes-mcp                  # MCP stdio 服务器（pyproject 里的 console 入口）
# CLI 演示（在仓库 checkout 里跑：git clone ... && cd cae-lanes/cae_lanes）
python creo.py smoke           # CREO-SMOKE-DONE
python comsol.py --name demo --L 0.75 --H 0.15 --freqs 150,450,900
```

每个 CLI 末尾都打一个 ASCII 判定词（`CREO-SMOKE-DONE`、`SIMLIB_*_DONE`……）——给队列/CI 车道按日志判定用的，不看退出码。

## 最小示例（不用装 COMSOL/Abaqus）

有两个纯 Python 小工具，`pip install cae-lanes` 后立刻能跑：

```python
from cae_lanes.comsol import k_comsol, health_check
print(k_comsol(700))
# -> (12.90371047389089-0.6451855236945445j)
print(health_check(3, [1, 2, 3], A=[0.1, 0.2, 1.0]))
# -> ('SUSPECT', ['A[2]=1.0000 恰为 1.0000 ⇒ 病态解, 该档作废'])
```

`health_check` 是护栏之一：在信任数字之前，把 "A == 1.0000" 的病态情况标出来。
重的车道需要真要装软件（COMSOL、Abaqus、Creo，见各车道前提）。没有它们时，
仍可用 `comsol_k`、`comsol_health`、`judge_log`、`mesh_check`、流程图工具和 3D 查看器工具。

也可以直接跑内置的离线演示（波数、PASS/SUSPECT 自检、特征值、工具列表）：

```bash
cae-lanes-demo
```

## 配置（CAE_* 环境变量）

路径都在 `cae_lanes/config.py` 里，全部可用环境变量覆盖（`CAE_*`）。装完后跑 `cae-lanes-doctor`
看看本机哪些能用、该设哪个变量：

```bash
cae-lanes-doctor
```

| 环境变量 | 作用 | 默认值（作者的 Windows 布局） |
|---|---|---|
| `CAE_COMSOL_ROOT` | COMSOL 安装根（派生 `bin/win64/comsolbatch.exe` 与自带 `javac`） | `D:\COMSOL64\Multiphysics` |
| `CAE_COMSOL_WORKDIR` | COMSOL 工作目录 | `D:\comsol_work` |
| `CAE_ABAQUS_WS` | Abaqus 工作区根（runner / 作业脚本） | 空 |
| `CAE_ABAQUS_RUN` | Abaqus 求解运行根（`.odb` 落盘处，需大磁盘） | `D:\temp\abaqus_batch` |
| `CAE_PY3` | 分析侧 Python 3 解释器 | `D:\python\python.exe` |
| `CAE_TORCH_PY3` | 带 torch 的 Python 3（可空） | 空 |
| `CAE_CREO_ROOT` | Creo 安装根 | `D:\PTC\Creo 12.4.0.0` |
| `CAE_CREO_EXE` | Creo 可执行文件（默认由 `CAE_CREO_ROOT` 派生） | `<root>\Parametric\bin\parametric.exe` |
| `CAE_CREOSON_DIR` | creoson 目录 | `~/dsh-plugins/creoson` |
| `CAE_CREOSON_PORT` | creoson 端口 | `9056` |
| `CAE_VIEW3D_ROOT` | view3d 根目录 | `D:\view3d` |
| `CAE_VIEW3D_PORT` | view3d 端口 | `8178` |
| `CAE_PANA_ROOT` | PanaParaMesher（`parallel_tetmesh`）根 | `D:\parallel_tetmesh\parallel_tetmesh` |
| `CAE_PANA_MPIEXEC` | MPI 启动器（需在 PATH） | `mpiexec` |
| `CAE_PANA_WORK` | PanaPara 工作根（必须 ASCII） | `D:\panamesh` |

路径不对时对应功能会找不到可执行文件——跑 `cae-lanes-doctor` 看该设哪个变量。
纯 Python 的几个（`comsol_k`、`comsol_health`、`judge_log`、`mesh_check`）不需要任何路径配置。

### 可选依赖（extras）

基础安装零依赖；只装自己要用的车道：

| extra | 安装 | 开启 |
|---|---|---|
| `cae-lanes[cad]` | `build123d` | `builder` 车道 / `cad_build` MCP 工具（OpenCASCADE 参数化建模） |
| `cae-lanes[creo]` | `creopyson` | `creo` 车道 |
| `cae-lanes[diagrams]` | `pymupdf`、`playwright` | `tikz_flow` 出 PNG（另需 TeX 工具链）/ `render_mermaid`（另需 Edge） |
| `cae-lanes[all]` | 以上全部 | |

## MCP 服务器（stdio，零依赖）

`cae_lanes/mcp_server.py` 暴露 20 个工具。重活不在进程内执行——工具只**生成命令 + 判定词**交给你的任务队列。`view3d_*` 例外：只把文件拷进被盯的 inbox（默认 `D:\view3d\inbox`，可用 `CAE_VIEW3D_ROOT` 改）并报告状态，任何 AI 会话都能把仿真结果推到手机可看的 3D 查看器（`.odb`→动画包，`.stp/.step`→STL，`.vtk/.vtu` 序列→动画，`.bdf/.nas`→STL 网格）。

| 工具 | 作用 |
|---|---|
| `cad_build` | build123d 参数化 CAD 模板：`abh_duct` / `plate_holes` / `flange_duct`（一次调用=一个 STP 零件） |
| `comsol_k` | COMSOL 口径波数（正分支；共轭分支事故护栏） |
| `comsol_read_csv` | 解析 COMSOL Data export CSV |
| `comsol_solve_cmd` | 2D COMSOL 求解的队列命令（含判定词） |
| `comsol_eval_snippet` | Java `EvalGlobal` 取数段（每行 ≤20 个数） |
| `comsol_eig` | 热黏特征值 → f / 衰减 / Q |
| `comsol_health` | 结果健康检查：`A==1.0000` 病态、`|S11|` 负值、网格档位… |
| `creo_cmd` | Creo 操作：ensure / smoke / open / export-step / params-set / dims-set / mass |
| `creo_status` | creoson(9056)/Creo 是否存活 |
| `abaqus_check` | py2.7 静态检查（`flush=`、print 非 ASCII） |
| `abaqus_disk` | Abaqus 运行根可用空间 |
| `abaqus_cmd` | gen / run / extract / analyze 四段命令构建 |
| `view3d_drop` | 投递结果到 3D 查看器 inbox |
| `view3d_list` | 查看器状态（在途转换/已入库/URL） |
| `view3d_clean` | 删除查看器条目（产物+inbox+溯源） |
| `mesh_refine` | PanaParaMesher 并行四面体细化（plan / run / convert） |
| `mesh_check` | .inp 节点/单元计数 + ±5% 期望核对 |
| `judge_log` | 日志文本判定（rc 不可信） |
| `tikz_flow` | 论文用 TikZ 流程图 |
| `render_mermaid` | mermaid → PNG |

```json
{ "mcpServers": { "cae-lanes": { "command": "cae-lanes-mcp" } } }
```

（没装包时：`{"command": "python", "args": ["cae_lanes/mcp_server.py"]}`）

## 各车道前置要求

- **COMSOL**：本地安装（在 6.4 上测过），Java 工具链随装。STL 导入免费；STEP 导入需要 CAD Import 模块（不作假设）。
- **Abaqus**：Abaqus 2022 风格命令行；`abaqus python` 是 Python 2.7——静态检查会管。
- **Creo**：Creo Parametric 2.0+ 带免费 J-Link，本地部署 [creoson](https://github.com/SimplifiedLogic/creoson)（见 `creo.py` 文档串）。

## 为什么叫「车道」

因为「在我机器上能跑」不是车道。这里的每条车道 = 已验证的通路 + 判定词 + 冒烟测试 + 一份写下来的死路清单。AI 驱动 CAE 软件时，这个库就是厂商手册忘写的那部分。

## 致谢 / Credits

- **[PanaParaMesher](https://atomgit.com/yanhekaiyuan/parallel_tetmesh)**（`parallel_tetmesh`，另见 [gitcode](https://gitcode.com/yongcae/parallelTetmesh)）——
  **大连理工大学** 工业装备结构分析优化与CAE软件全国重点实验室（炎核 CAX 开源开放平台）的并行四面体网格细化程序：
  MPI + METIS 分区、边界节点 ID 同步、无需合并步骤；LGPL。
  本仓库的 `mesh_refine` MCP 工具 / `cae_lanes/panamesh.py` 是对它的**集成封装**
  （调 `PanaPara.exe` / `ResultRead.exe`，plan/run/convert 三模式 + 护栏）——算法与程序归原作者所有。
  据我们所知（2026-12），这是第一个把 PanaParaMesher 接进 MCP 的集成。

## 相关

配套 **[dsh-quest](https://github.com/Amano-Tooko/dsh-quest)**：给 AI agent 的任务车道服务（后台任务、机器判定验收、回执、自动修复）。cae-lanes 造出来的长 COMSOL/Abaqus 作业，可以交给它跑并拿回判定。

如果这个项目对你有用，点个 star 会让更多人看到它。

License: MIT.
