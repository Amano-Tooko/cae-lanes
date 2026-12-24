# 中心圆孔板的应力集中 | Plate with a central hole

在 300 × 100 × 1 mm 的板上开一个直径 20 mm 的圆孔，沿长边施加 10 MPa 均匀拉应力。求孔顶环向应力，检查局部细化的收敛性，并用同一输入文件交叉验证两种求解器。开放流程只需要 build123d、Gmsh、CalculiX 和 Matplotlib。

![四分之一模型孔边网格和轴向应力场](field.png)

## 开源复现

使用本工作树，Python 3.10–3.14。下列命令从仓库根目录运行。在 Ubuntu 或 WSL Ubuntu 内可先装 `sudo apt install calculix-ccx libglu1-mesa python3-venv`，然后在虚拟环境中运行。

```bash
python -m pip install -e ".[plate]"
python -m cae_lanes.plate study --out demo_out/hole
python -m cae_lanes.plate check --out demo_out/hole
python -m cae_lanes.plate study --out demo_out/wide --length 1200 --width 400
```

Windows 可用原生 ccx（PATH 或 `CAE_CCX_EXE`），也可从能启动 WSL 的 Python 调用 Ubuntu 内的 ccx。WSL 发行版默认 Ubuntu，可设 `CAE_CCX_DISTRO`。遇到 Wsl/E_ACCESSDENIED 时可直接在 Ubuntu 内执行。实测环境为 Windows Python 3.13、build123d 0.13.0、Gmsh 4.15.2、Matplotlib 3.10.8 和 Ubuntu CalculiX 2.21。

- study 只接受新目录，保存全板 STEP、参数、每级的 plate.msh、mesh.json、plate.inp、solver.log、plate.dat、[汇总](summary.json)、[收敛图](convergence.png)和孔边云图。check 从原始文件重算并核对汇总。数值验收通过时输出 `PLATE-STUDY-OK`，失败返回非零退出码。
- CLI 也可用 `cae-lanes-plate`。MCP 的 `plate_cmd` 输入例如 `{"out":"demo_out/hole-test","levels":5,"initial":6}`，只返回命令和验收关键词。求解结束后用 `plate_check` 传同一个 out。指定 abaqus_dir 时复核对照报告。
- 可调参数包括 `--length --width --thickness --diameter --young --poisson --traction`（mm、MPa），以及初始四分之一孔弧分段数 `--initial`、级数 `--levels` 和收敛限值 `--tol`。建议保持薄板、线弹性和远端加载假设。算例允许 2 ≤ L/W ≤ 10 和 0.05 ≤ d/W ≤ 0.5，基准阈值不保证适合每组参数。

## 建模和网格

复用 [plate_holes](../../cae_lanes/cad_build.py)，将 mm 转为模板要求的 m，由模板输出 mm 制 STEP。只在本算例开启单孔居中。Gmsh 读取实体，将 CAD 的 XZ 面转入求解 XY 面，截取第一象限，核对面积 (LW − πd²/4)。孔边采用二次曲边，尺寸随距孔边的距离线性增加，远场目标尺寸 W/16（实际边长可超过目标）。每级孔弧分段翻倍，检查单元最小雅可比行列式为正。图中仅画二次单元角点连线。

采用六节点平面应力三角形 CPS6，E = 210000 MPa，ν = 0.3。在 x = 0 上约束 U1，在 y = 0 上约束 U2。孔壁和上边界自由。右端各二次边按 1∶4∶1 分配一致节点力，四分之一板合力为 500 N。每级均核对合力和对称约束。

## 理论与取数

1. 以毛截面应力 σ₀ = 10 MPa 归一化。[Kirsch 无限板解](https://www.fracturemechanics.org/hole.html)在孔边给出 σθθ/σ₀ = 1 − 2 cos(2θ)，θ 从拉伸轴起算，孔顶为 3。
2. 令 q = d/W。[有限宽度拟合式](https://mechanics.ju.se/SolidMechanics/ShearStress.html)的基准是净截面应力，K净 = 3 − 3.14q + 3.667q² − 1.527q³。换算到毛截面，K毛 = K净/(1−q)。本例 q = 0.2，K净 = 2.506464，K毛 = 3.13308。该经验式用于对照，有限长板的边界条件仍会影响偏差。
3. 孔顶 (0, d/2) 处 σθθ = S11。读取 DAT 积分点应力。[CalculiX 展开 CPS6](https://feacluster.com/CalculiX/ccx_2.18/doc/ccx/node483.html) 后具有三层积分点，厚度方向按 5∶8∶5 平均。Abaqus 使用三个面内积分点。两边都将三个面内点线性外推到角点，取相邻单元预测的算术平均。表中 K 使用该孔顶值，原始积分点最大值另存为 peak_ip_s11_MPa。
4. 独立复核采用自由孔壁的平面应力条件，沿孔边二次边在孔顶求切向位移导数，以 Eεθθ 估算应力。该估计与积分点外推使用不同的后处理，但共享同一位移解。

## 五级实测

![孔周应力](../../docs/review/stress.png)

[五级数据](summary.json) · [七级数据](../../docs/review/comparison.json)

取 |Kᵢ − Kᵢ₋₁| / |Kᵢ|。最后连续两级均 ≤ 0.3% 才通过。最细级与有限板拟合式的差异要求 ≤ 1.5%，与切向应变复核差异 ≤ 0.5%。每级反力相对不平衡 < 0.1%，对称面受约束位移分量 < 10⁻⁸ mm。若有 Abaqus 对照，每级相对于 Abaqus 的差异要求 ≤ 0.5%。JSON 中相对量均用小数。

默认五级 CalculiX 孔顶应力为 31.5873 MPa。另将长宽放大四倍、孔径不变，得到 [q = 0.05 的宽板结果](wide.json)，CalculiX K毛 = 3.01456，距无限板解 0.4852%，通过宽板额外的 1% 检查。

## 可选 Abaqus/Standard 对照

仅在有许可时执行。以下 PowerShell 示例使用刚生成的默认五级输入文件，按顺序各跑一次。比较程序逐级核对输入文件，并要求 DAT 有分析完成标记和完整数据表。

```powershell
$source = (Resolve-Path demo_out/hole).Path
$target = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("plate-" + [guid]::NewGuid()))).FullName
foreach ($n in 6,12,24,48,96) {
    $dir = (New-Item -ItemType Directory -Path (Join-Path $target "arc-$n")).FullName
    Copy-Item -LiteralPath "$source/arc-$n/plate.inp" -Destination $dir
    Push-Location $dir
    try {
        abaqus job=plate input=plate cpus=1 interactive
        if ($LASTEXITCODE -ne 0) { throw "Abaqus failed on mesh $n" }
    } finally { Pop-Location }
}
python -m cae_lanes.plate compare --out $source --abaqus-dir $target
python -m cae_lanes.plate check --out $source --abaqus-dir $target
```

本地对照汇总与纯开源汇总分开保存。不同 Gmsh 版本生成的非结构网格可能略有差异，对照须使用本次生成的相同输入。

## 七级复核

[English](README.en.md) · [技术报告](../../docs/review/REPORT.zh.md) · [逐级诊断](../../docs/review/diagnostics.json)

```bash
python -m cae_lanes.plate study --levels 7 --out demo_out/audit/plate
python -m cae_lanes.plate check --out demo_out/audit/plate
python -m tools.plate_review demo_out/audit
```

最后一步按原网格补算 12 组厚度对照。如有许可，将上方脚本的输入目录改为 `demo_out/audit/plate`，新建目标目录 `demo_out/audit/abq`，分段加上 192、384。对照后运行 `python -m tools.plate_review demo_out/audit --compare`。384 段 CalculiX K毛为 3.159404。
