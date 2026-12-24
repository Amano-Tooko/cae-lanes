# 可复核的静力计算 · 0.5.0

[安装](../../README.zh.md#start) · [悬臂梁](../../examples/calculix_cantilever/README.md) · [开孔板](../../examples/plate_hole/README.md) · [许可范围](../../DEPENDENCIES.md)

## 梁的数值一致性与物理假设

1000 × 10 × 10 mm 梁，E = 210 GPa，ν = 0.3，根部固定，末端等分恒向载荷。下表是同一 640 单元 C3D8I 网格的端面平均 U3，单位 mm。[四组数据](audit.json)

| 载荷 | Euler–Bernoulli | 线性 | NLGEOM | 挠度降幅 |
|---|---:|---:|---:|---:|
| 1 N | −1.904762 | −1.894290 | −1.894282 | 0.000393% |
| 100 N | −190.476190 | −189.428976 | −182.863200 | 3.46609% |

线性结果随力成比例。100 N 下线性挠跨比约 19%，根部名义弯曲应力 600 MPa，未指定屈服强度。该工况仅作数值基准。1 N 下名义应力 6 MPa，几何非线性影响小，适合与小斜率梁理论比较。[五级网格](beam-1N.json)的端面平均位移最终为 −1.901859 mm。

![线性误差和几何非线性](curves.png)

## 孔顶应力

板尺寸 300 × 100 × 1 mm，孔径 20 mm，毛截面拉应力 10 MPa。孔顶 (0,10) 的环向应力等于 S11。四分之一模型受力 500 N。按厚度权重 5∶8∶5 平均 CalculiX 的三层积分点，再按三角形重心坐标外推至角点，取相邻单元预测均值。

[七级网格](comparison.json)的末级为每象限 384 段。孔顶外推 S11 为 31.59404 MPa，积分点最大值 31.55457 MPa，自由孔壁切向位移导数估计 31.52247 MPa。反力 −500.0000013 N。[有限宽度拟合](https://mechanics.ju.se/SolidMechanics/ShearStress.html)以净截面为基准，换算到毛截面为 3.13308。计算值 3.159404 相差 0.8402%。无限板 Kirsch 解为 3。

![局部网格](geometry.png)
![孔顶应力](stress.png)

[厚度对照与网格质量](diagnostics.json)采用相同面内网格，在 48、96、192、384 段各补算 3 种厚度。384 段厚度为 0.1、0.5、1、2 mm 时，孔顶应力依次为 31.53070、31.55984、31.59404、31.65740 MPa。单元厚度展开可能影响结果，尚不能据此唯一归因。

![应力提取方式与厚度影响](diagnosis.png)

## 验收与复现

相邻变化取 |本级 − 上级| / |本级|，完整序列的最后两次均须 ≤ 0.3%。梁第一次变化为 0.2086%，下一次增至 0.4760%，单步可能误判。位移、孔顶应力和能量各有不同的收敛行为。孔顶 U2 有微小非单调变化。¼ 板的 ½F·U 仅作辅助指标。角点三角形质量最低约 0.649，相邻尺度比最高约 1.702。局部网格未整体等比缩放，未报告 Richardson 外推或 GCI。

实测 CalculiX 2.21。七级网格采用 Gmsh 4.15.2，另在 WSL Ubuntu、Python 3.12 和 Gmsh 5.0.0 环境验证开源流程。不同版本网格可能略有变化。Windows 通过 WSL 调用，原生 Windows ccx 未验证。

从源码根目录安装 plate 扩展，运行 `python -m tools.review_figures` 可用归档数值和 fields.npz 重绘图表与动画。`python -m tools.beam_review demo_out/loads` 和 `python -m tools.plate_review demo_out/audit` 可按教程执行额外求解。CI 入口为 [verify_open.sh](../../tools/verify_open.sh)。
