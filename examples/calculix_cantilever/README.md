# CalculiX 悬臂梁 | Open cantilever benchmark

从同一份参数生成三维结构化网格、求解线弹性静力问题、读取节点位移与约束反力，并输出变形图和收敛曲线。默认流程只用 Python、[CalculiX](https://www.calculix.de/) 和 Matplotlib。下方命令从本仓库根目录运行，使用包含该功能的源码。无需 Nastran、Abaqus 或其许可证。

## 复现

Ubuntu / WSL Ubuntu 中，先安装 ccx 和绘图依赖。也可在 Python 虚拟环境中安装 `python -m pip install -e ".[calculix]"`。

```bash
sudo apt-get update
sudo apt-get install calculix-ccx python3-matplotlib
python3 -m cae_lanes.calculix run --out demo_out/beam-single
python3 -m cae_lanes.calculix study --out demo_out/beam-study
```

每次用新目录，防止旧结果通过验收。无绘图库可加 `--no-plot`。安装本地包后也可用 `cae-lanes-calculix` 替代 `python3 -m cae_lanes.calculix`。Windows 可设 `CAE_CCX_EXE` 指向原生可执行文件，默认搜索 PATH 中的 ccx。未找到时探测 WSL Ubuntu（可用 `CAE_CCX_DISTRO` 指定发行版），通过工作目录传递输入文件。在部分 Windows venv 中调用 WSL 会返回 E_ACCESSDENIED，可直接在 Ubuntu 内运行上述命令。仓库所在盘需挂载到 WSL。

- `run` 默认使用原网格。示例改参数命令为 `python3 -m cae_lanes.calculix run --load 50 --mesh 80 8 8 --out demo_out/half`。可调 `--length --width --height --young --poisson --load`，载荷是沿 −Z 的正值大小。
- `study` 默认从 10×1×1 开始，三方向每级都翻倍。可用 `--mesh 20 2 2 --levels 4 --tol 0.003` 指定初始网格、级数和相对变化限值。执行完整序列后判定。每级限制 10 万单元，求解超时 600 秒。
- 每级的 `beam.inp`、`solver.log`、`beam.dat` 和 `beam.frd` 保留在 `level-N/`。汇总见 [summary.json](summary.json)。其中所有相对误差为比值，乘 100 得百分数。仅所有检查通过时退出码为 0 且打印 `CALCULIX-RUN-OK`。
- MCP 工具 `calculix_cmd` 接受例如 `{"out":"demo_out/new-study","study":true}`。它返回 argv、命令、工作目录和成功标志，沿用 Nastran 的设计，求解由本地进程或任务队列执行。完成后 `calculix_check` 传同一 out，重读 CalculiX 输入、日志和数据表并核对汇总。外部参考值来自仓库摘要或可选的 Abaqus 导入，复核时不重新执行商软。

## 可比条件与计算口径

[原始 Nastran SOL 101](../nastran_cantilever/README.md) 与本例共用 [Beam](../../cae_lanes/cantilever.py) 的节点编号、坐标及六面体连接表。原 BDF 文本回归测试要求逐行一致。规则长方体直接生成六面体，保留原拓扑，无需引入 CAD 布尔运算或四面体重网格。

- 1000 × 10 × 10 mm，E = 210000 MPa，ν = 0.3。固定 x = 0 面全部平移自由度（实体节点无独立转角）。末端总力 −100 N 在面上各节点等分，原网格共 25 个节点，各 −4 N。加密后保持合力及合力矩，节点力分配随网格变化，因此收敛曲线包含载荷离散的影响。
- Nastran 为 CHEXA，CalculiX 与 Abaqus 为 [C3D8I](https://www.feacluster.com/CalculiX/ccx_2.18/doc/ccx/node30.html)。非协调模式改善一阶实体的弯曲表现。不同求解器的单元实现可有差异。
- 梁理论参考为 δ = −PL³/(3EI) = −190.476190 mm，I = bh³/12。用于比较的是端面所有节点的 U3 算术平均。变形图按位移 1 倍绘制 y = 0 侧面，着色为节点 U3。
- 端部挠度约为梁长的 19%。为保持 SOL 101 对照，本例采用小变形线弹性假设。它只检验线性算例，不能据此推断实际大挠度、屈服或固定端峰值应力收敛。

![真实位移比例下的侧面](deformed.png)

## 可选同网格复核

如持有相同模型的本地 SOL 101 结果，可将 CAE_NASTRAN_REFERENCE 设为 make_evidence.py 生成的 result_summary.json 路径。仅默认 40×4×4 模型比较节点 1011 的 U3，使用前自行确认载荷、单位和编号。

可选 Abaqus 对照需要自己的许可。下列命令生成同一模型，仅更换输出请求。选择 Abaqus 支持的工作目录。

```bash
python3 -m cae_lanes.calculix abaqus-input --out abq-ref
(cd abq-ref && abaqus job=beam input=beam cpus=1 interactive)
python3 -m cae_lanes.calculix study --out demo_out/with-abq --abaqus-dat abq-ref/beam.dat
```

导入时会核对同目录的 beam.inp 和分析完成标志。纯开源运行省略 Abaqus 字段。

## 五级实测

| 网格 | 单元数 | 平均 U3 (mm) | 理论误差 | 相邻变化 |
|---|---:|---:|---:|---:|
| 10×1×1 | 10 | −188.13420 | 1.2295% | — |
| 20×2×2 | 80 | −188.52738 | 1.0231% | 0.2086% |
| 40×4×4 | 640 | −189.42898 | 0.5498% | 0.4760% |
| 80×8×8 | 5120 | −189.93850 | 0.2823% | 0.2683% |
| 160×16×16 | 40960 | −190.18590 | 0.1524% | 0.1301% |

![截面平均位移与网格误差](convergence.png)

相邻变化为 |uᵢ − uᵢ₋₁| / |uᵢ|。最后两次变化均 ≤ 0.3% 才判定该位移指标达到默认收敛要求。另要求最细级理论误差 ≤ 1%，适用时同节点跨求解器偏差 ≤ 0.1%。所有层均检查反力平衡误差 ≤ 0.1%、固定端各位移分量绝对值 < 10⁻⁹ mm、末端向下、无求解器告警及节点表完整。最细级固定端合反力为 +99.99994 N。以上阈值用于本细长梁的回归测试，自定义短厚梁可能不满足梁理论阈值。

## 小载荷与大转角复核

[English](README.en.md) · [审查报告](../../docs/review/REPORT.zh.md) · [四组原始表格的复算结果](../../docs/review/audit.json)

```bash
python -m cae_lanes.calculix study --load 1 --out demo_out/beam-light
python -m cae_lanes.calculix check --out demo_out/beam-light
python -m tools.beam_review demo_out/loads
python -m tools.beam_review demo_out/loads --check
```

首页采用 1 N。[五级结果](../../docs/review/beam-1N.json)最终为 −1.901859 mm，与[小斜率梁理论](https://en.wikipedia.org/wiki/Euler%E2%80%93Bernoulli_beam_theory)相差 0.1524%。100 N 下，640 单元开启几何非线性后挠度降低 3.47%。无屈服数据，不能据此确认材料安全。
