# CAE Pocket · 三维静力、双件装配与模态

v0.9.0 Beta 本机算例。原快速静力和工作站多面参考点耦合仍可使用。

## 在手机或电脑上试算

1. 进入「试算三维轴拉」。展开「分析类型」，选「三维静力 · 多面与装配」。手动建模时可先建一个实体，再点「三维仿真」。
2. 点「双件压合示例」或「侧压张开示例」，检查「零件与接触」「材料 · 手动输入」「载荷与约束」。示例会替换当前分析设置，建议在新建的轴拉算例里体验。
3. 点「三级求解」。在结果下拉菜单选择「界面压强」，旋转、点选 B 面，读取节点编号、法向力、分摊面积、压力和开口。返回位移或应力分量查看整体。高倍静力变形仅供演示。
4. 点「载荷与网格」，切到「模态 · 固有频率与振型」，点「轴向模态示例」和「求解振型」。点频率切阶。动画按归一化特征向量正负往复，滑块控制示意幅值。色标为无量纲振型，不代表受迫位移，播放速度不代表物理频率。
5. 要试自己的两个零件，分别建模保存。打开零件 A，在「零件与接触」选「粘结」或「无摩擦」，选另一个工程作为 B 或复制 A。B 保存独立几何快照。变更 B 时需重设其支承及载荷。面心对齐后可设两个面内偏移。修改条件会撤下旧结果。
6. 新增条件后轻点实体表面，或在列表选零件与面号。按需添加多个固定、指定 Ux/Uy/Uz、合力和均布压力。每一项合力均完整施加一次，分给多个面的合力需先自行分配。正压力向内。装配面不能再施加边界。检查约束是否足够限制每个零件的刚体运动。
7. 使用「导出 JSON」保留三档网格、边界条件、材料、原始结果及判据。单项结果 JSON 用于核对，恢复工程请使用原设备工程记录。导出包含模型和可能的零件名，请自行保管。

## 单位和范围

- 直接填写每件的杨氏模量 E（1 至 1,000,000 MPa）和泊松比 ν（0 至 0.45），模态另填密度 ρ（kg/m³）。位移 mm、力 N、应力 MPa、能量 N·mm、频率 Hz。示例材料仅供解析对照。实际设计应使用经确认的材料值。
- 各向同性、小应变线弹性，默认四节点常应变四面体。单件静力可选[直边 TET10 及弯曲示例](TET10.md)。最多 40 条面条件。以连接的平面片为单位选面，曲面按离散平面片处理。应力为单元积分点值。Mises 由完整应力张量计算。切片和显示插值不参与验收。
- 手机和浏览器离线支持小型长方体和沿 Z 直拉伸的实体，可含通孔。单件本机划分上限 1750 节点。新分析路径可向同版已配对工作站提交封闭边界，用 Gmsh 划分复杂形体，方程仍在本机求解。普通网页离线版无配对。工作站只接收 1 至 2 个零件的 v、t、volume，不接收路径或命令。两条新分析路径合计上限 2500 节点，并设带宽和内存上限。等级 5、8、12 为网格尺度参数。
- 装配限两件一个接口，仅平移，法向相反且平行于全局坐标轴，位于两件的最外侧。A 接口须为无孔凸面并完整覆盖 B。初始间隙不超过较短零件跨度的 5%，粘结须零间隙。粘结约束三向相对位移。无摩擦只传法向压力，需自行约束自由滑动。只处理初始投影的小滑移。暂无摩擦、任意曲面搜索、大滑移、多体接触链和预应力模态。
- 求解器将 B 节点投影到 A 面三角形，用重心坐标约束两套独立网格，活动集释放受拉节点并闭合穿透节点。超过 25 次或状态循环即停止。界面压强取法向节点力除以节点分摊面积，正压负拉。张开节点不传力。单元峰值、局部压强与接触面积未判定收敛。
- 每级检查单元体积、支承、力与力矩平衡、残差、应变能。重开前从原始场复核约束、应力、界面分配、合力和特征方程。静力检查要求连续两次加载面平均位移向量组、应变能和界面合力的相对变化均 ≤2%，单元数逐级增加，最大应变分量 ≤1%。零应变能的刚体分离仅诊断。数值检查不能替代实物安全评估。
- 模态使用单件或粘结装配，须有足够的零位移支承并移除所有静力载荷。求解 Kφ = ω²Mφ，ρ 乘以 10⁻¹² 换成 t/mm³，使用一致质量矩阵、带状 Cholesky 分解、逆子空间迭代和 Rayleigh–Ritz 投影。取最低四阶，节点最大振型向量模长归一到 1。相对特征残差和质量正交误差须小于 10⁻⁶。逐阶检查两次频差 ≤2%、共同几何顶点 MAC ≥0.90。按频率次序比较，近重根、模态交换或共享采样点不足时需单独复核。低阶通过不代表高阶通过。

## 公开合成算例与回归

下表为本地测试结果。每根标准杆长 60 mm，截面 20 × 10 mm，E = 200000 MPa，ν = 0，ρ = 7850 kg/m³。

| 工况 | 独立依据和结果 |
| --- | --- |
| 两件串联压合 | A 左端固定，B 右端 Uy = Uz = 0，右端 10 MPa。N = 2000 N，FL/(EA) 得总压缩 0.006 mm，U = 6 N·mm。初始间隙 0.001 mm 时端部移动 0.007 mm。 |
| 刚体分离 | 同样支承，撤压，指定右端向外 0.001 mm。所有界面节点张开，法向力为零，仅诊断。 |
| 局部张开 | 维持 10 MPa，B 负 Y 面加 +400 N。粗、中、细接触节点分别 6/9、9/12、9/15。细级能量变化约 5.57%，仅诊断。 |
| 不同零件 | A 60 mm、B 30 mm 粘结，同截面 10 MPa 压缩。端均 −0.0045 mm，界面力 2000 N。 |
| 变截面体验证 | 长 60 mm、宽 20 mm，厚度从 10 降至 7 mm，ν = 0.3。固定左面，右面 +1400 N，斜顶 0.05 MPa。反力 (−1397, 0, 60) N。细级加载面位移变化约 11.25%，仅诊断。 |
| 导向杆 | 左端固定，±Y 面 Uy = 0，±Z 面 Uz = 0。纵向基频 √(E/ρ)/(4L) = 21031.436 Hz。三档实算 21095.519、21054.440、21040.824 Hz，细级偏差 +0.04464%。前两阶通过，三四阶仅诊断。 |
| 悬臂杆 | 只固定左端。第一阶在三档分别为 4061.38、3258.53、2926.75 Hz，弯曲模态网格未收敛。 |

独立 Python 参考程序用形函数梯度和工程应变矩阵组装刚度，接触用拉格朗日乘子重算。还用 SciPy 求广义特征值并计算全自由度质量加权 MAC。匹配网格的三组接触对照中最大节点法向力差小于 10⁻⁶ N。相同网格与一致质量矩阵下，前四阶相对频差小于 2 × 10⁻¹²，MAC 均大于 0.99999。相同离散方程吻合不等于几何离散已收敛。

| 导向杆细网格 | Pocket Hz | CalculiX C3D4 Hz | 相对 CalculiX |
| --- | ---: | ---: | ---: |
| 1 | 21040.824 | 21048.36 | −0.0358% |
| 2 | 63348.596 | 63557.37 | −0.3285% |
| 3 | 83200.370 | 84572.40 | −1.6223% |
| 4 | 103629.503 | 105542.90 | −1.8129% |

同网格直接对比未达到 10⁻⁵ 的相对一致性目标。带 --ccx 时记录到 build/mech-qa/ccx-comparison.json，本例预期返回退出码 2，不能计作跨求解器一致。另一个独立实验只将参考程序的质量积分从一致质量 V(I+11ᵀ)/20 改为重心一点 V11ᵀ/16，每个系数均乘密度。四阶结果与本次 CalculiX DAT 最大相对差约 3.52 × 10⁻⁷。该实验解释本例差异，不推断其他单元、版本和工况。

## 同一离散口径的独立复核

这项检查只针对本地导向杆、CalculiX 2.21、C3D4、相同的节点与连接、材料、约束、未加预应力的线性振动。每档用相同的输入分别做普通频率提取和 `*FREQUENCY,SOLVER=MATRIXSTORAGE`。通过 solid.dof 的节点号与方向对齐所有自由度，并读取 solid.sti 和 solid.mas。普通求解用 solid.dat 频率和 solid.frd 全部节点特征向量复核。振型用质量加权 MAC 比较，整体反号不影响判定。本试件四阶可分离，不用于判断重根。

令 J 为 4 × 4 全 1 矩阵，I 为单位矩阵。每个平移方向按下式组装，方向间无质量耦合。

- Pocket 默认对线性四面体的形函数乘积进行精确积分，每个单元质量块为 ρV(I+J)/20，对角为 ρV/10，非对角为 ρV/20。
- 本次 CalculiX 导出矩阵与重心一点积分 ρVJ/16 一致。重心处四个形函数均为 1/4。该矩阵保留非对角项。单元总质量相同，非均匀运动的惯性权重不同。

用 Frobenius 范数计算相对差，分母取对应独立组装矩阵的范数。

| 等级 | 自由度 | 导出 K 与独立 K | 导出 M 与重心 M | 导出 M 与一致 M |
| --- | ---: | ---: | ---: | ---: |
| 5 | 75 | 9.80e-15 | 6.56e-16 | 0.36525 |
| 8 | 176 | 2.32e-12 | 4.17e-12 | 0.36362 |
| 12 | 348 | 1.10e-14 | 7.40e-15 | 0.36386 |

质量矩阵范数差不能解释为频率误差。为避免要求重心质量矩阵可逆，复核程序用 SciPy 求 Mφ = μKφ，取最大的四个正 μ 并换算 f = 1/(2π√μ)。

| 独立复算口径 | 对照 | 三档四阶最大相对频差 | 最小 MAC |
| --- | --- | ---: | ---: |
| 导出 K、导出 M | CalculiX DAT / FRD | 3.14e-7 以内 | >0.99999 |
| 独立 K、独立重心 M | CalculiX DAT / FRD | 3.14e-7 以内 | >0.99999 |
| 导出 K、独立一致 M | Pocket 实际导出 | 2.04e-12 以内 | >0.99999 |

第三行是 SciPy 对导出刚度和独立质量的组合求解。CalculiX 默认结果未被更换。以上对照确认该杆上的差异可由质量积分解释。三档的默认结果直接对比仍全部超过 1e-5，原网格收敛结论保持不变。不可据此宣称两个产品默认结果一致，也不能将本例结论外推到其他材料、求解器版本或单元。

读已有浏览器导出的导向杆 JSON，另选一个不存在的输出目录。以下命令不会修改原证据。运行前需配置可用的本地 CalculiX。

```powershell
python -B tools/canvas_abc/solid/test_modal_mass.py
python -B tools/canvas_abc/solid/verify_modal_mass.py --source build/mech-qa/modal-zh-393.json --out build/mass-recheck
```

检查 audit.json 中两个独立字段。matched_reference_pass 表示同口径矩阵和振型通过，direct_pass 表示原始默认结果直接符合 1e-5。当前预期为 true 和 false，进程返回 2。只有两项都通过才返回 0。输入不匹配、求解失败或同口径检查失败按异常退出，不产生通过报告。

## Repeat the checks

Use the development checkout and [build prerequisites](BUILD.md), including a fresh rebuild of band.wasm with the new factor reuse export. Install NumPy, SciPy, Playwright, Chrome, Gmsh and a local CalculiX executable for the full comparison. All examples use synthetic geometry. No solver service or commercial software is required for the offline app.

```powershell
$a='tools/canvas_abc'
$s="$a/solid"
python -B $a/fem/compile.py
python -B $a/build.py
python -B $a/free/cad.py
python -B $a/pages.py --out build/mech-preview
New-Item -ItemType Directory -Force build/mech-qa
$env:MECH_OUT='build/mech-qa'
node $s/test_advanced.cjs
python -B $s/advanced_browser.py
python -B $s/advanced_browser.py --quick --web build/mech-preview/pocket/index.html
python -B $s/verify_advanced.py --gmsh
# Independent cross-code check. Expect exit 2 for the documented mass mismatch.
python -B $s/verify_advanced.py --gmsh --ccx
node $s/test_mechanics.cjs
python -B $s/test_volume.py
python -B $s/browser.py --desktop-only
python -B $a/test_canvas_ui.py --offline build/mech-preview/pocket/index.html
```

**English quick start.** Choose **3D axial bar** and open **Analysis**. Select **3D statics · Faces & assembly**, then **Try two parts in compression** or **Try partial separation**. Solve three levels, select **Interface pressure** and tap the face for nodal forces. Select **Modes · Frequencies & shapes**, load **Try guided axial modes**, solve and select a mode. Use **Animate mode** to view normalized eigenvectors. Each part has independent E and ν, plus positive density for modes. Only one planar bonded or frictionless interface is supported. Modes require one restrained solid or a bonded pair. Results are diagnostic when refinement fails. No thermal, frictional, large sliding or prestressed modal solver is included in this increment.
