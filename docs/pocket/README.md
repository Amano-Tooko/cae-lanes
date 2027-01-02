# CAE Pocket · Android Beta

[工作站下载与公开桁架示例](WORKSTATION.md) · [本机多面静力、双件接触与模态](MECHANICS.md) · [上一版下载](https://github.com/Amano-Tooko/cae-lanes/releases/tag/v0.8.1)

[English](README.en.md) · [浏览器直接试算](https://amano-tooko.github.io/cae-lanes/pocket/) · [下载 APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk) · [签名与构建](BUILD.md) · [版本说明](RELEASE.md)

v0.9.0 支持中文和英文。网页可用 `?lang=en` 或 `?lang=zh` 直达，也可在页眉切换并记住偏好。Android 跟随设备语言，应用内可切换。工程名和输入保留原文，本地文字指令仍按中文规则解析。旧版 v0.8.0 APK 保持中文界面。

[独立站首页](https://caepocket.cn/)按需加载工程台。「我的工程」可打开工程列表和下载完整离线版。进入工作台后可导出本机备份，备份中可能包含个人工程和图片，请自行保管。切换域名、浏览器或使用下载的文件不会自动迁移工程。详见[升级保护与验证](NEXT-01.md)。

手机可以独立完成画轮廓、选边、划网格、加密、静力求解和点选查询。手机与网页使用同一套本地计算内核。网页没有工作站配对。原来的[三维查看器](https://amano-tooko.github.io/cae-lanes/)回放预计算的开源算例。

| 入口 | 可以做什么 | 范围 |
| --- | --- | --- |
| ＋ 新工程 / 导入 DXF | 从空白画薄板、打偏心孔、选局部边段、点、孔壁，检查力和力矩 | 全域平面应力，一次三角形，最多 4,400 节点 |
| 模板与专项 | 规则矩形中心圆孔，固定总力或面力，观察孔边收敛 | 四分之一对称，6 / 12 / 24 / 48 孔弧分段 |
| 三维建模 / STL / 转三维 | 局部设备计算小型长方体和沿 Z 直拉伸体，旋转、剖切、查单元 | 线弹性，单固定面和单受力面，最多 1,750 节点。可显示的表面未必可求解 |
| 配对工作站 | Gmsh + CalculiX 体网格，普通三维三级求解或登记 STEP 的多面耦合、参考点位移和几何非线性 | 需要单独启动电脑。登记工况一次一张网格，单次成功不能证明收敛 |

## 升级与开始使用

已安装正式 v0.8.1 Beta 的用户请先导出重要结果，完成手头的计算，直接打开[同签名更新包](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk)，按系统提示更新。**不要卸载或清除数据**。更新后从「我的工程」查看原有模型和结果。若提示签名冲突，请先核对[包名、证书与摘要](RELEASE.md)。不同签名的测试包无法直接覆盖。

扫码和一次性码配对需要 v0.9.0 应用与同版本工作站。更新电脑端后重新配对。保留 [v0.8.0 安装包](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.0/CAE-Pocket-beta.apk)与[旧版连接教程](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.md)供仍使用原版的用户查阅。不能依赖覆盖降级恢复数据。

- 打开本地构建的 `build/pages/pocket/index.html`。点「立即开始建模」从空白二维画布绘制自己的轮廓，或点「体验仿真算例」打开可编辑的中心开孔板。试着修改端面拉应力，再点「划分网格 → 48 → 四级仿真」。对比时选同一档网格。
- 「下载 Android」指向已发布的 Beta 安装包。「我的工程」可打开和重命名当前浏览器保存的工程，页面与安装包各自保存草稿。
- 「试算三维轴拉」在设备上计算。「双孔板回放」用内置偏心双孔板生成，支持切换四档网格及点选单元，不提交新计算。地址后加 `#replay` 或 `?case=two-hole` 可直达。父路径的 CalculiX 结果回放独立保留。
- 大模型优先看[工作站配对、找回任务和数值复验](DUAL.md)。同一可信局域网可直接扫码，手动码需要已有私有转发。浏览器试算、Android 离线模式均无需联网求解。

## 先试一分钟

1. 浏览器打开上方试算页，点「三维轴拉」。Android 用户核对[摘要与证书](RELEASE.md)，按系统提示安装「CAE Pocket」，点「三维轴拉校验」。包名 `org.caelanes.pocket.beta`，与旧实验包各自保存，不能自动迁移草稿。最低 API 26，建议保持 Android System WebView 更新。三维需要 WebGL 2、WebAssembly 和 DecompressionStream。
2. 点「三级求解」。60 × 20 × 10 mm 直杆，E = 200000 MPa，ν = 0，左端固定，右端轴向 2000 N。核对端位移 0.003 mm、轴向应力 10 MPa、应变能 3 N·mm。点单元查看积分点应力与最近节点位移。按「静力演示」只缩放已有位移。
3. 回到工程，选「二维开孔板」或「模板与专项 → 新建长板示例」。在 300 × 100 × 1 mm、孔径 20 mm 的长板上点「划分网格」，逐级查看，选择孔边加密并求解。图中是加密后的 48 段结果。保持整端合力 1000 N，将厚度从 1 改到 2 mm，名义应力从 10 降至 5 MPa，孔顶应力应约减半。保持端面拉应力 10 MPa 则合力翻倍，孔顶应力应基本不变。
4. 试画自己的板，参阅[自由二维操作与约束](../../tools/canvas_abc/free/README.md)及[三维载荷、网格与提取口径](../../tools/canvas_abc/solid/README.md)。提交改动后需要重新求解。重要结果请导出，摘要不能还原整个工程。浏览器与应用分开存储，清除数据或卸载会清空草稿。

<p><img height="370" src="media/android-plate.png" alt="Android 孔边加密及孔顶 S11"> <img height="370" src="media/android-bar.png" alt="Android 轴拉查询"> <img height="370" src="media/static-displacement.gif" alt="横向力下的静力位移缩放"></p>

前两张为 Android 14 模拟器，动图为浏览器。动图将轴拉示例的 Fx 清零、Fz 设为 −400 N，展示 0–160 倍静力变形。该弯曲工况网格尚未收敛，仅作诊断。

## 选用电脑工作站

推荐先用 [Windows 工作站](WORKSTATION.md) 在可信局域网扫码配对。下面是旧式私有隧道的源码启动办法。

按[构建说明](BUILD.md)准备 v0.9.0 源码、前端和开源求解环境。普通三维轴拉在电脑运行 `python -B tools/canvas_abc/station.py --phone-port 14828` 即可。按[配对说明](DUAL.md)建立私有转发，相机权限只用于扫码，也可选择二维码图片或手输一次性码。

要登记多面耦合 STEP 算例，请改用以下 PowerShell 命令从仓库根目录运行，每次为算例选择新的输出目录。

```powershell
python -B tools/canvas_abc/solid/bar.py build/bar --verify
$session = [guid]::NewGuid().ToString('N')
python -B tools/canvas_abc/desktop.py serve $session --solids --fixture build/bar/bar.json --phone --phone-port 14828 --minutes 60
```

- 先在电脑打开命令打印的 `/pair` 地址，可从管理页进入 `/solid`。服务只监听 127.0.0.1。手机通过已有的私有隧道转发 14828 到电脑同号回环端口，扫码或输入本次「端口-配对码」。请勿转发管理页端口。应用不会自动建立隧道。没有隧道时用电脑网页试算，手机可在「三维工况 / 回放」打开手动转移的结果 JSON。远程计算要主动提交，普通本机试算无需账号、Quest 或联网。
- 「工作站 · 多面耦合」读取登记的 20 × 8 × 4 mm 直杆。固定和耦合各两个面，面积各 32 mm²，给参考点轴向位移 0.02 mm，E = 1000 MPa、ν = 0。小变形理论反力 32 N、应力 1 MPa。核对后再单独打开几何非线性试算。登记几何保存在电脑，发送给手机的模型和结果含几何信息。仅使用可信本地配置，勿分享配对码。
- 退出可按 Ctrl+C。若要恢复，用同一会话编号把命令中的 `serve` 改成 `resume` 并重新配对。手机停止等待后电脑任务可能继续，先取回原任务。
- 工作站重读原始结果并检查场完整性、固定端、耦合和反力。导入结果回放仅做结构与工况核对。数值检查、网格收敛、独立对照分别判断。网格未收敛或应变超限时仅供诊断。局部应力峰值、接触、塑性、失效和真实结构安全均不在本版验收范围。
