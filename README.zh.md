<!-- mcp-name: io.github.Amano-Tooko/cae-lanes -->

<h1 align="center">cae-lanes</h1>
<h3 align="center">让 AI 完成工程仿真，并验证计算结果。</h3>
<p align="center">从参数化建模、网格划分到求解与数值验收。<br>直接在浏览器中交互查看真实有限元计算结果。</p>
<p align="center"><a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/README.md">English</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/README.zh.md">简体中文</a></p>
<p align="center">
  <a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh"><b>在线体验</b></a> ·
  <a href="#start">快速开始</a> ·
  <a href="#responses">九个本机工况</a> ·
  <a href="#examples">标准算例</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/MCP-CLIENTS.md">MCP 接入</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/tree/main/plugins/orca-cae-lanes">Orca 插件</a> ·
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.md">使用文档</a>
</p>
<p align="center">
  <a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh"><img alt="Live Demo" src="https://img.shields.io/badge/Live_Demo-Open_3D_viewer-007d73?style=for-the-badge"></a><br>
  <a href="https://pypi.org/project/cae-lanes/"><img src="https://img.shields.io/pypi/v/cae-lanes?color=087f78" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab" alt="Python 3.9+">
  <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-193655" alt="MIT"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml"><img alt="Open verification" src="https://github.com/Amano-Tooko/cae-lanes/actions/workflows/open-verification.yml/badge.svg"></a>
  <a href="https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Amano-Tooko%2Fcae-lanes/versions/latest"><img src="https://img.shields.io/badge/MCP-Registry-4355a1" alt="MCP Registry"></a>
  <a href="https://www.tensorblock.co/mcp/servers/github-amano-tooko-cae-lanes-5388c77c"><img src="https://mcp-index.tensorblock.co/v1/servers/github-amano-tooko-cae-lanes-5388c77c/badge.svg" alt="TensorBlock MCP Index"></a>
  <a href="https://github.com/Amano-Tooko/cae-lanes"><img src="https://img.shields.io/github/stars/Amano-Tooko/cae-lanes?style=social" alt="Stars"></a>
</p>

[![cae-lanes · CalculiX · WebGL](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/media/readme.gif)](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh)

## 为什么使用 cae-lanes

<table>
<tr><td width="50%" valign="top"><strong>参数化建模</strong><br>修改几何和材料参数，重复生成同系列的模型与求解输入。</td><td width="50%" valign="top"><strong>网格划分</strong><br>通过 Gmsh 加密孔边，逐级比较网格密度与计算结果。</td></tr>
<tr><td width="50%" valign="top"><strong>自动化求解</strong><br>本机运行 CalculiX，或为已获授权的商业软件生成求解命令。</td><td width="50%" valign="top"><strong>数值验收</strong><br>核对日志、约束、反力、理论偏差和网格收敛，保留失败诊断。</td></tr>
<tr><td width="50%" valign="top"><strong>交互式可视化</strong><br>旋转模型，叠加网格与云图，查询节点和开孔板积分点。</td><td width="50%" valign="top"><strong>AI 工作流</strong><br>通过 Python 和 MCP 接入智能体，可选 Quest 后台执行与复核。</td></tr>
</table>

## 在线体验

拖动模型旋转，点击网格查值，移动滑块比较各级结果。也可选择自动演示。在线版回放预计算的 CalculiX 结果，新工况需在本地求解。

<table>
<tr><td width="50%" valign="top"><strong>1 N 悬臂梁</strong><br><a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh"><img width="100%" alt="1 N 悬臂梁" src="https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/beam.png"></a><br>梁端会弯曲多少？端面平均竖向位移为 <b>−1.901859 mm</b>。<br><a href="https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh">在线操作</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/calculix_cantilever/README.md">本地复现</a></td><td width="50%" valign="top"><strong>中心开孔板</strong><br><a href="https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh"><img width="100%" alt="中心开孔板" src="https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/plate.png"></a><br>应力在哪里集中？孔顶 S11 达 <b>31.594 MPa</b>。<br><a href="https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh">在线操作</a> · <a href="https://github.com/Amano-Tooko/cae-lanes/blob/main/examples/plate_hole/README.md">本地复现</a></td></tr>
</table>

<a id="responses"></a>
## 九个本机响应工况

[交互查看九个工况的用途与命令](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=zh) · [准备结果与启动](https://github.com/Amano-Tooko/cae-lanes/blob/v0.7.0/docs/viewer/responses.md)

在线演示和基础安装可直接回放悬臂梁、开孔板。九个响应工况需要用对应的本机授权软件生成标准算例结果。公开包提供模板和复核代码，不含商业求解结果或许可证。

| 本机工具 | 工况 | 可核查内容 |
|---|---|---|
| MSC Nastran | ① SOL 105 屈曲　② SOL 103 固有振型 | 欧拉临界力、网格细化、归一化振型 |
| MSC Nastran | ③ SOL 108/111 频响　④ SOL 109/112 瞬态 | 对照直接法与模态法，选频看幅相，拖动时程看衰减 |
| Abaqus/Explicit | ⑤ 杆的轴向振动　⑥ 双杆接触碰撞 | 帧位移、能量、接触力与冲量 |
| COMSOL 压力声学 | ⑦ 直管　⑧ 二维支管　⑨ 三维声学黑洞支管 | 查询声压，联动透射损失与三维剖切，比较无环支管 |

已有三维支管结果时，可在其同级目录运行以下命令。打开终端打印的地址并选择“响应分析”。频率扫描只给出离散峰，**峰位与峰高尚未严格收敛**。

~~~bash
python -m pip install "cae-lanes[responses]==0.7.0"
cae-lanes-response --sbh ./sbh-run --port 8786
~~~

<a id="start"></a>
## 快速开始

**1 · [打开在线演示](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh)** — 无需登录、密钥或安装。

**2 · 安装本地查看器**

~~~bash
python -m pip install cae-lanes==0.7.0
cae-lanes-viewer
~~~

打开终端显示的回环地址。安装包已包含两套算例，查看结果无需安装求解器。

**3 · 运行并复核开源算例**

建议在全新 Python 3.12 环境运行，单独安装 CalculiX（ccx）。plate 扩展安装 build123d、Gmsh 和绘图依赖，每次使用新的输出目录。

~~~bash
# Ubuntu / WSL Ubuntu
sudo apt-get install -y calculix-ccx libglu1-mesa libxft2 libxrender1 libxcursor1 libxinerama1 libsm6
python -m pip install "cae-lanes[plate]==0.7.0"
python -m cae_lanes.calculix study --load 1 --out demo_out/beam
python -m cae_lanes.calculix check --out demo_out/beam
python -m cae_lanes.plate study --levels 7 --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
~~~

**4 · 接入智能体**

在 Codex、DSH 或通用 MCP 客户端中设置 stdio 命令 <code>cae-lanes-mcp</code>，先调用 <code>cae_cases</code>。服务提供 29 个工具，包括命令生成与结果复核。 [MCP](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/MCP-CLIENTS.md)

<a id="examples"></a>
## 标准算例与数值验证

| 工况 | 模型 | 复核结果 |
|---|---|---|
| 小载荷梁 | 1000 × 10 × 10 mm · E = 210 GPa · 1 N · 40,960 C3D8I | U3 = −1.901859 mm · Euler–Bernoulli = −1.904762 mm · 误差 0.1524% |
| 开孔板 | 300 × 100 × 1 mm · Ø20 mm · 10 MPa · 每象限 384 段 | 毛截面 Kt = 3.1594 · 有限宽修正 = 3.13308 |
| 宽板 | 1200 × 400 × 1 mm · Ø20 mm | 毛截面 Kt = 3.0146 · Kirsch = 3 |

动画放大静力位移。[100 N 工况](https://amano-tooko.github.io/cae-lanes/?case=nonlinear&lang=zh)在相同的 640 单元网格上比较线性与几何非线性解。孔顶 S11 经过外推和节点平均，积分点最大 S11 为 31.555 MPa。有限宽修正已从净截面换算至毛截面。验收结论仅适用于这些算例。

[![网格收敛](https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/review/curves.png)](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh)

[数值复核](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/verification.md) · [数值归档](https://github.com/Amano-Tooko/cae-lanes/tree/main/docs/review)

## 软件支持

| 工具 | 覆盖范围与要求 |
|---|---|
| Web Viewer | 静态回放或本地查看，浏览器需支持 WebGL 2 |
| CalculiX | 开源静力求解与验收，需本机安装 ccx |
| Gmsh · build123d | 开源网格与参数化 STEP，通过 plate 扩展安装 |
| Abaqus · COMSOL · MSC Nastran | 部分输入、命令、检查或结果接口。实际求解需本地安装和商业许可。 |
| Creo | 通过 Creoson 调用部分参数化功能，需已授权的 Creo |
| Quest | 可选的本地后台执行与工作流管理 |

[Quest](https://github.com/Amano-Tooko/dsh-quest) · 建模 → 网格 → 求解 → 读取 → 独立复核 → 收敛验收 → 报告。两套算例均可脱离 Quest 独立运行。

[MIT](https://github.com/Amano-Tooko/cae-lanes/blob/main/LICENSE) · [第三方许可](https://github.com/Amano-Tooko/cae-lanes/blob/main/DEPENDENCIES.md) · [完整指南](https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/GUIDE.zh.md) · [Changelog](https://github.com/Amano-Tooko/cae-lanes/blob/main/CHANGELOG.md) · [Releases](https://github.com/Amano-Tooko/cae-lanes/releases)
