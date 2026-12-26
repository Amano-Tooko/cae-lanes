# 弹性杆碰撞与支管消声器 · Local benchmarks

两组工况均从零构造。模板只生成固定标准算例，不读用户工程。使用源码工作树、Python 3、NumPy、Matplotlib 和可用 WebGL 2 的浏览器。运行求解需要本机已授权的 Abaqus/Explicit 和 COMSOL 压力声学，查看已有结果无需再次启动求解器。Abaqus 命令需在 PATH 中，COMSOL 采用项目的 CAE_COMSOL_ROOT 和配套 JDK。

## 复现

在源码根目录执行。示例将商业结果置于工作树外。请选用可写的短英文路径和新目录。已存在的网格目录不会被覆盖。两个算例可以分别使用，服务端只需传入相应的一项或两项。也可追加到原有响应查看器启动命令。

```powershell
python -m examples.local_response.impact ../impact-run
python -m examples.local_response.silencer ../muffler-run
python -m examples.local_response.serve --impact ../impact-run --muffler ../muffler-run --port 18972
```

- [接触碰撞](http://127.0.0.1:18972/response?case=impact) 支持 ODB 帧回放、时程拖动、接触与分离定位、速度和位移云图。底部可选接触力、端面间隙、质心速度、能量或选中节点位移。左右杆的速度标注为质心速度，右侧 V1 为所选节点速度。浅色带为有正接触力的时间区间。
- [支管消声器](http://127.0.0.1:18972/response?case=muffler) 可拖动选频、跳转至通带或离散峰、查询采样点、显示瞬时声压或幅值。底部可切换透射损失、网格对照、功率和测点幅相。网格对照曲线分别来自中、细网格，场图始终显示细网格。虚线为独立的四分之一波长估计。按播放键从幅值切换回瞬时声压。
- 真实帧与频率按最近采样点选择。时间以读数为准，1× 用 10 秒回放整段碰撞，频域相位每 3 秒旋转一周。浏览器导出当前曲线 CSV、模型 PNG 和曲线 PNG。使用 Ctrl+C 停止服务。
- 默认 CLI、MCP 和静态站点不含这些数据。仅回环服务接收结果查询，浏览器获取数字快照。结果目录、日志、模型及浏览器导出均应留在可信本机。文件摘要用于发现意外改动，不能证明文件来源。

## Abaqus/Explicit

两根等质量杆长 0.4 m，方截面边长 0.08 m，初始间距 0.02 m，左右初速分别为 +5、−5 m/s。E = 100 MPa，ρ = 1000 kg/m³，ν = 0。两杆轴向自由，所有节点横向受限。每杆 32、64、128 个 C3D8R，端面为独立节点，左 S2 与右 S1 使用无摩擦硬接触及运动学约束。开启几何非线性，保留默认体黏性，无质量缩放。总时长 6 ms。

求解后用 Abaqus Python 只读提取 IMPACT 步的 U1、V1、双侧 CNORMF、CPRESS 与整体能量。查看器按真实比例变形，不放大接触间隙。每侧分别对四个节点求和，两侧力应大小相同且方向相反。由四节点等面积分担核对压力。由单元质量八等分计算节点集中质量及各杆动量。由 V1 重算动能，与按场帧时间插值的 ALLKE 比对。ETOTAL 使用原始历史极值，另核对 ALLIE、ALLVD、ALLAE 和外功。

一维小应变估计采用 c = √(E/ρ)，首次接触时间为间隙除以相对速度。理想持续时间 2L/c，平台力 ρcAv，单杆理想冲量 2mv。程序在理论接触时段中央 60% 统计平均力。接触起点是首个正力帧，持续时间为首末正力帧时间差，分离按钮跳至其后首个零力帧。接触力积分采用非等间距梯形公式。平台力偏差须小于 1%，持续时间与理想冲量偏差各小于 3%，冲量与右杆动量增量差小于 0.3%，回弹速度相对理想值的偏差小于 6%，原始总能量漂移小于 1%。还要求随网格加密，冲量及最终质心速度向理想值靠近。阈值仅用于该标准算例，不更改其他工作流。

模型用于检查一维波传播和端面接触。单层截面、横向约束、有限时间步和数值耗散均影响结果，不用于塑性损伤、局部接触应力或真实构件安全评估。

## COMSOL 压力声学

主管长 1 m、高 50 mm，封闭支管位于中点，宽 40 mm、深 200 mm。两管合并成一个相通流体域。介质无损，声速 343 m/s，密度 1.225 kg/m³。入口指定总声压 1 Pa，出口平面波辐射，其余边界声硬。无背景流、热黏损耗与结构耦合。150–750 Hz 每 10 Hz 采样，370–450 Hz 加密至每 2 Hz，共 93 个频点。自动网格从 3、2 到 1。

采用 exp(+iωt)。在距支管两侧开口边缘各超过两个主管高度的直段独立拟合 p = A exp(−ikx) + B exp(ikx)。上游系数为 A、B，下游为 C、D。相同介质及截面下，R = |B/A|、T = |C/A|、TL = −20 log₁₀(T) dB。入口总压含反射波，不能直接代替入射幅值。显示场使用 p/A，将入射幅值统一为 1 Pa 并以入射相位为零点。瞬时值取 Re[(p/A) exp(iθ)]。色标在相同场类型下跨频点固定。三维视窗沿厚度拉伸 30 mm 仅供观察，正背面共享同一二维场。三角片由采样点重建，剔除跨越凹角外部的面片，校核总面积 0.058 m²。

- 每频点检查功率残差 |R² + T² − 1| 小于 10⁻⁴、逆向波和归一化拟合残差小于 10⁻³。另用入口总压和上游独立第二测点反解入射波，以出口均压重算 TL，最大差须小于 0.005 dB。
- 一维无损支管参考为 10 log₁₀[1 + (w tan(kd)/(2H))²]。离 c/(4d) 超过 120 Hz 的频点要求与该参考偏差小于 1.2 dB。采样峰频率偏差小于 5%。接口近场会影响有效支管长度。
- 中细网格离散峰频差不超过 2 Hz，最大透射幅值差须下降并小于 0.01。离细网格采样峰超过 20 Hz 的频点要求中细网格 TL 差小于 0.35 dB。无损模型在透射零点附近极敏感。程序不将离散峰高用于性能验收。

## English quick guide

Generate one or both studies with the commands above. Use new, writable ASCII directories outside the repository. Reuse existing results by running only the server command. No Nastran folder is needed for these two studies. Append `&lang=en` to either link for English. Scrub the time or frequency plot and use Space for playback. Impact uses actual nodal displacements at true scale, with lateral restraint and frictionless hard contact. The two displayed body speeds are mass averages. The pressure benchmark uses a 2D lossless field extruded for viewing. Pressure is normalized to a 1 Pa incident wave. TL is based on wave separation, with an independent two-probe check. The sampled peak height is mesh-sensitive. Keep results and exported images on the local machine.

Run `python -m unittest discover -s tests` without commercial licenses. For browser regression of the full eight-study configuration, use the [full viewer instructions](README.md) with both additional result folders and the matching port.
