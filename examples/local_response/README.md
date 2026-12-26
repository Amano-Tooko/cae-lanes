# 本地响应查看器 · Local response viewer

[0.7.0 安装包入口与九个工况](../../docs/viewer/responses.md) · [English setup](../../docs/viewer/responses.en.md)

使用源码工作树中的标准算例和已授权的本机软件。常规查看器、MCP 和静态网站不会加载本模块的结果。所需 Python 包为 NumPy、Matplotlib 和 Pillow。需要支持 WebGL 2 的浏览器。

[三维声学黑洞与无环支管对照](SBH.md)使用三维四面体网格，可单独运行。

[接触碰撞与支管消声器的独立运行方法](IMPACT_AND_MUFFLER.md)不需要 Nastran 结果。

从源码根目录运行。使用 Nastran 时，先参考 [SOL 105](../nastran_buckling/README.md) 和 [SOL 103、108、111、109、112](../nastran_dynamics/README.md) 准备两组结果。以下示例采用工作树以外的新目录，避免把商业软件数据纳入版本管理。COMSOL 批处理仅验证过 Windows 下可写的纯英文短路径。请用自己的独立输出目录替换命令中的示例目录。求解目录已存在时请换新路径。

```powershell
python -m examples.nastran_buckling.column ../column-run --solve
python -m examples.nastran_dynamics.study ../dyn-run ../dyn-plots --solve
python -m examples.local_response.templates explicit ../explicit-run
python -m examples.local_response.templates duct ../duct-run
python -m examples.local_response.serve --column ../column-run --dynamics ../dyn-run --explicit ../explicit-run --duct ../duct-run --port 8786
```

已生成结果时只运行最后一行。未使用 Abaqus 或 COMSOL 时，去掉对应求解命令和最后一行的可选参数。启动复核失败时检查原始输出，不能用别的工况补文件。按 Ctrl+C 停止。默认启动方式 `python -m cae_lanes.viewer` 不会开启响应路由。

- [本地主页](http://127.0.0.1:8786/) 选“响应分析”。也可打开 [响应查看器](http://127.0.0.1:8786/response)。参数 `?case=buckling`、`modal`、`sweep`、`pulse`、`bar`、`duct`、`impact`、`muffler` 或 `sbh` 选择算例。`&lang=en` 启用英文，`&theme=light` 启用浅色。
- 旋转、平移、滚轮缩放及点击节点沿用已有 WebGL 渲染器。切换屈曲网格或振型用上方按钮。频带或时间轴支持点击、连续拖动、方向键和滑块。切换直接法与模态法保留同一采样点。空格播放或暂停。PNG 和当前曲线 CSV 在浏览器中生成。
- 工况复核在启动时执行。浏览器只接收经筛选的数值快照，结果接口要求回环地址、同源 POST 及专用请求头。没有云端上传或远程求解。回环服务不提供多用户隔离，请只在受信任的本机运行。请自行保管本地浏览器导出及截图。

## 读取口径

| 视图 | 数据与限制 |
| --- | --- |
| 屈曲 | 已核验 CBAR 卡片的截面沿真实节点平移后连接。只显示节点平移，不重建截面转角或应力。位移按最大模态平移归一化，截面为 10 × 15 mm。五级网格均可切换。临界力为特征值乘参考载荷，不推断真实崩塌。 |
| 模态 | F06 两个自由节点 T1 的整体最大绝对值归一化。质量块尺寸和弹簧外形为示意。振型相位由余弦演示，曲线保留原归一振型，瞬时读数随相位改变。 |
| 谐波 | 按节点、采样频率读取复位移。幅值为复数模，相位为 atan2，场为 Re(U exp(iθ))。节点 3 的两个局部峰可直接跳转。自动放大随选频而变，做跨频幅值比较请看未放大的数值或关闭自动倍率。 |
| 瞬态 | 直接显示对应 F06 采样，不重构中间时刻。曲线分别显示两自由节点，实际时间以读数为准。 |
| 显式杆 | 读取 ODB 导出的 C3D8R 连接、节点 U1、V1 及能量。显示外表面，按真实帧时间选取最近帧。切换位移和能量曲线。 |
| 直声管 | COMSOL 二维压力声学。按所选点显示幅频和相频，色标为实际瞬时声压。重建三角形仅用于在导出点间显示，不能当作原生求解网格。 |

1× 演示周期为 3 秒，时间历程在 10 秒内回放。各阶特征向量的正负号没有绝对物理意义。示意放大、色谱与图形插值均不参与验收。

## 两个从零构造的模板

**Abaqus/Explicit** 采用长 1 m、截面 60 × 60 mm 的固定–自由杆，E = 210 GPa，ρ = 7800 kg/m³，ν = 0。横向自由度约束，初速度为 sin(πx/2L) m/s。无质量缩放、接触、材料非线性或体黏性。令 ω = π√(E/ρ)/(2L)，理论轴向位移为 v₀(x) sin(ωt)/ω。计算两个周期，实际帧数依显式积分步长而定。16 和 32 单元都必须满足位移及速度归一最大误差小于 1%、初始能量 7.02 J 的总能量漂移与人工能量占比小于 0.5%。另核对动能随时间的变化及网格加密。运行需要 PATH 中的 abaqus 命令及其自带的 odbAccess。此处提供的是自由振动模板，未复现任何实际冲击项目。

**COMSOL** 复用 cae_lanes.comsol.Comsol2D，0.9 × 0.12 m 硬壁直声管，入口 1 Pa，出口平面波辐射。c = 343(1+0.02i) m/s，采用 exp(+iωt)。100 至 1000 Hz，间隔 25 Hz。逐点核对 exp(−i·2πfx/c)，两级网格的复压最大绝对误差均须小于 0.002 Pa，细化后误差应下降。需已授权的压力声学模块、COMSOL 批处理和 JDK。按需设置 CAE_COMSOL_ROOT。模板不接收任意工程或私有文件。

## 测试

```powershell
python -m unittest discover -s tests
python tools/viewer_response_test.py --port 8786 --out ../local-check
python tools/viewer_response_test.py --port 8786 --browser msedge --out ../edge-check
```

浏览器测试需要 Playwright、已安装的对应浏览器及运行中的本地响应服务。单元测试使用独立构造的数据，无需商业许可证。

## English quick guide

Run the commands above from the repository root. The Nastran folders are required only as a pair for Nastran studies. [Rod impact and side-branch acoustics](IMPACT_AND_MUFFLER.md) also run independently. Only the solve commands need licensed software. Open the local response page and switch modes in the top strip. Click or drag the plot to select a sample. Space toggles playback. Cycle playback is illustrative. Time histories use the nearest actual frame. Colors and automatic magnification are display aids. The mechanical symbols represent a lumped system and the acoustic surface reconnects exported 2D samples. Keep all native reports, exports and screenshots on the local machine. This example does not import arbitrary production projects.
