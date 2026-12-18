# cae-lanes — 详细文档

> 详细文档，正文见 [README](../README.zh.md)。

## 车道

| 模块 | 驱动什么 | 亮点护栏 |
|---|---|---|
| `comsol` | 2D 参数化声学、A/B 波分解、结果健康检查 | COMSOL 约定的 `k` 分支；`A==1.0000` 病态解判定；stdout 每行 ≤20 个数 |
| `comsol3d` | 3D 直管/阶梯管、EvalGlobal 取数、STL 几何导入 | Extrude 前 `run("wp1")`；`dom3d` 断言；无 CAD Import 模块也能导入 STL |
| `abaqus` | gen → run → extract → analyze 四段命令构建 | 不信 rc 的信日志判定；py2.7 `flush=`/非 GBK 静态检查；磁盘配额护栏 |
| `nastran` | MSC Nastran 批处理（本机 2020 SP1 实测）：SOL 101 悬臂梁、f06 判定、pyNastran 读 OP2 位移/应力、NH5RDB → nastran-gif-tool 变形 GIF | f06 里 `FATAL` 优先于 `END OF JOB`；OP2 要 `PARAM,POST,-2`，2020 版 HDF5 要 `MDLPRM,HDF5,2`；静态单域 HDF5 自动合帧（gif_tool 只取 `DOMAIN_ID>=2`）；pyNastran 的 stdout 已重定向以保护 MCP stdio |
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

### 4b. 有限元分析 ③ — MSC Nastran 静力（实体悬臂梁）

![Nastran 悬臂梁变形 GIF](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/examples/nastran_cantilever/beam_deform.gif)

MSC Nastran 2020 SP1 SOL 101，1000×10×10 mm 钢悬臂梁，640 CHEXA / 1025 GRID，端部 100 N：最大 |U| = 189.44 mm（节点 1011；Euler–Bernoulli 190.48 mm，差 −0.55%），峰值 von Mises 642.45 MPa（名义 600 MPa，固支端角点单元）。GIF 由 `nastran-gif-tool` 从单域静态 HDF5（合成 12 帧 ramp）渲染。详见 [examples/nastran_cantilever](https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/nastran_cantilever/README.md)。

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
python -m cae_lanes.nastran run --bdf examples/nastran_cantilever/beam.bdf --workdir out/beam
python -m cae_lanes.nastran gif --bdf examples/nastran_cantilever/beam.bdf --h5 out/beam/beam.h5 --out out/beam/deform.gif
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
| `CAE_NASTRAN_ROOT` | MSC Nastran 安装根（派生 `bin\nastran.exe`） | `D:\MSC.Software\MSC_Nastran\2020sp1` |
| `CAE_NASTRAN_EXE` | `nastran.exe`（缺省由 `CAE_NASTRAN_ROOT` 派生） | `<root>\bin\nastran.exe` |
| `CAE_NASTRAN_GIF_TOOL` | `nastran-gif-tool` 目录（master 分支，含 `gif_tool_v2.py`） | `D:\nastran-gif-tool` |
| `CAE_PYNASTRAN_SRC` | pyNastran 源码目录（未 pip 安装时 sys.path 兜底） | `D:\pyNastran-main\pyNastran-main` |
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
| `cae-lanes[nastran]` | `pyNastran`（Python <3.13；PyPI 锁定 numpy<2）、`h5py` | `nastran` 车道读 OP2 / HDF5 帧（3.13+ 用 `CAE_PYNASTRAN_SRC` 指向源码） |
| `cae-lanes[diagrams]` | `pymupdf`、`playwright` | `tikz_flow` 出 PNG（另需 TeX 工具链）/ `render_mermaid`（另需 Edge） |
| `cae-lanes[all]` | 以上全部 | |

## MCP 服务器（stdio，零依赖）

`cae_lanes/mcp_server.py` 暴露 25 个工具。重活不在进程内执行——工具只**生成命令 + 判定词**交给你的任务队列。`view3d_*` 例外：只把文件拷进被盯的 inbox（默认 `D:\view3d\inbox`，可用 `CAE_VIEW3D_ROOT` 改）并报告状态，任何 AI 会话都能把仿真结果推到手机可看的 3D 查看器（`.odb`→动画包，`.stp/.step`→STL，`.vtk/.vtu` 序列→动画，`.bdf/.nas`→STL 网格）。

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
| `nastran_cmd` | MSC Nastran 求解命令构建（CLI 包装 + 裸 `nastran.exe`、cwd、f06 判据） |
| `nastran_check` | 判 f06 文本：有 `USER/SYSTEM FATAL MESSAGE` → failed；否则有 `END OF JOB` → ok |
| `nastran_op2` | 读 OP2 位移 / 应力峰值（pyNastran；可选 `node`） |
| `nastran_gif` | BDF + HDF5 → 变形 GIF（nastran-gif-tool；静态单域 HDF5 自动合帧） |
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
- **Nastran**：本机测的是 MSC Nastran 2020 SP1（Windows）；`nastran.exe job.bdf` 在 cwd 写 `.f06/.op2/.h5`。要出 GIF 请 clone `nastran-gif-tool` 的 **master** 分支（默认 `D:\nastran-gif-tool`）并设 `CAE_NASTRAN_GIF_TOOL`。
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
