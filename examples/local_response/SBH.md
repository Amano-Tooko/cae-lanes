# 三维声学黑洞支管 · Sonic black hole side branch

本地 COMSOL 压力声学基准。几何、材料参数和采样方案独立构造。原有二维支管算例仍可单独查看。三维基准使用 COMSOL 三维几何并求解全体积复声压，无轴对称或镜像约束。

## 运行

从源码根目录运行，要求 Python、NumPy、Matplotlib、Pillow 和支持 WebGL 2 的浏览器。仅重新求解需要已授权的 COMSOL 压力声学模块与配套 Java 编译器，实测 COMSOL 6.4 Windows 批处理。使用现有 CAE_COMSOL_ROOT 配置，选用工作树外可写、短英文路径。新作业目录不能与已有结果重名。

```powershell
python -m examples.local_response.sbh ../sbh-run --solve
python -m examples.local_response.sbh ../sbh-run
python -m examples.local_response.serve --sbh ../sbh-run --port 18973
```

第一行运行四个八环网格及一个无环对照。第二行从原始表、模型校验值及日志复核，不调用 COMSOL。第三行启动时再次复核，支持与原有响应算例参数并用。已有结果可以直接运行第三行。解算过程和浏览器服务分离。Ctrl+C 停止服务。

[打开三维模型](http://127.0.0.1:18973/response?case=sbh) · [English](http://127.0.0.1:18973/response?case=sbh&lang=en)

1. 初始显示声压幅值。单击图表或拖动频率轴切换到最近的实算点。右侧可直达各个离散峰。
2. “环板特写”显示环腔内壁。选择“剖切实体”“完整外表面”或“声场切片”，拖动 Z 滑块改变剖面。灰色截面来自圆环几何，不代表声压。关闭标注可导出清爽图像。
3. 彩色实体为空气域。V 表示真实四面体顶点，S 是剖面与单元棱边的交点。可点选可见顶点或剖面点。先线性插值实部和虚部，再计算模与相位。点选列表只列部分位置和当前点。工程复核使用双精度原始输出，展示转为单精度。图形插值不参与复核。
4. “瞬时声压”播放 Re[(p/A) exp(iθ)]，1 倍播放速度下 3 秒为一个示意相位周期。频率不随相位改变。支管壁面阻抗引入耗散。可在底部切换 TL、网格对照、无环支管对照、功率分配和测点幅相。对照曲线切换不改变当前八环细网格声场。模型 PNG、曲线 PNG 和当前曲线 CSV 只在浏览器本地生成。

## 模型与口径

沿 X 的矩形主管长 540 mm、高 60 mm、宽 80 mm，侧面正中连接轴线沿负 Y 的封闭圆筒，半径 32 mm、深 194 mm。用宽腔和窄孔圆柱组成空气域，与主管合并并去除相接的内部边界。八片环板厚 4 mm，节距 22 mm。第 i 片占据深度 22i−4 至 22i mm，i 从 1 到 8。内孔半径 rᵢ = 6 + 20[1 − (i−1)/7]² mm。无环管保持主管、筒径、深度和材料不变。

思路参考公开论文 [Acoustic muffling of the Sonic Black Holes](https://doi.org/10.1016/j.apacoust.2025.110949) 的支管式声学黑洞和[环腔消声器研究](https://doi.org/10.1016/j.jsv.2023.117825)。本模型用于辨认有限环腔带来的多峰特性，不复现任何一篇论文的试件或实验曲线。

采用静止空气，ρ = 1.21 kg/m³，c = 343 m/s。主管硬壁，入口总压 1 Pa，出口平面波辐射。支管内壁、端盖和所有环面使用统一实法向阻抗 Zₙ = ρc/0.004。该数值为可复算的等效耗散假设，无实测标定。未解析热黏边界层、细缝局部黏性、背景流和环板弹性。无法由这组结果证明波速趋零、无反射或实际样件达到相同降噪量。

100–1600 Hz 每 10 Hz 实算，共 151 点。低于主管第一横向截止频率 2143.75 Hz。取 exp(+iωt)，在 x < 0.14 m 和 x > 0.40 m 的直段分别最小二乘拟合 A exp(−ikx)+B exp(ikx) 和 C exp(−ikx)+D exp(ikx)。视图以入射幅值 1 Pa 为参考，采用 p/A。等截面、同介质下有

- TL = −20 log₁₀|C/A|，单位 dB。反射率为 |B/A|²，透射率为 |C/A|²。
- 相对壁面耗散功率由 COMSOL 直接积分支管全壁面 |p|²，乘以 ρc/Zₙ，再除以主管面积和 |A|²。功率残差为以上三项之和与 1 的绝对差。耗散曲线独立于两端拟合。
- 第二种算法由入口与上游单点复压解出入射波，取出口平均压力重算 TL。另对照无环支管的首峰与 c/(4L支) 估计。

## 复核边界

核对求解结束标志、源文件与模型校验值、三维坐标、四面体连接、实体体积、壁面积、每片孔沿和全部频点实虚部。按共享面去重提取外壁。体积相对差上限为 0.8%，COMSOL 壁面积与设计值相对差上限为 1%。逐频检查功率残差小于 0.002、归一化行波拟合误差小于 0.01、两种 TL 提取差值小于 0.03 dB。随网格加密，要求网格规模增长、最大功率残差下降、超过 3 dB 的局部峰数量一致且相邻等级峰位变化不超过一档。无环首峰偏差小于 8%。

这些检查针对该模板，不能作为连续频率峰高已收敛或系统级设计验收的证明。查看器报告最后两级全频段最大 TL 差。局部极值仅在已求解的频率网格上判定，不作平滑外推。标准运行保留每档 Branch3D.mph、Java、volume.txt、solve.log 和 run.json。另有匹配的 sbh1 子目录时，程序对额外 17 点复算作一致性检查。原始结果、含路径的 Java 作业文件及截图请保留本机，不复制到静态站点。

```powershell
python -m unittest discover -s tests
python tools/viewer_sbh_test.py --port 18973 --out ../check-sbh
python tools/viewer_sbh_test.py --port 18973 --browser msedge --out ../check-sbh-edge
```

## English

Use the commands above with a fresh directory outside the repository. Only solving needs COMSOL. The volume is requested on demand from the loopback server. Rotate the model, choose a cross section and move its Z plane. Click a visible vertex or an interpolated cut point to inspect its complex pressure. The four-level sweep, plain side branch, independent impedance-wall integral and two-probe check use the original data. The real wall impedance represents assumed losses. The model does not resolve thermoviscous layers or validate any particular hardware. Keep all generated models and exports local.
