# CAE Pocket · 手机与工作站

[中文首页](README.md) · [English](README.en.md) · [构建依赖](BUILD.md)

Android v0.9.0 Beta 配套使用 v0.9.0 工作站。v0.8.0 不支持新版配对协议，继续使用原组合时请参考[旧版说明](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.md)。从正式 Beta 升级时请导出重要结果，直接覆盖安装，保留应用数据。测试签名不能覆盖正式包。

可选 [Quest 任务中心](QUEST.md) 需要另装实现 Pocket v1 契约的本地服务。

局域网配对请看[工作站安装与样例](WORKSTATION.md)和[可信电脑与可选加密中继](REMOTE.md)。以下为独立的 CAE1 私有隧道路径。

## 从本机算例开始

打开构建产物 `build/pages/pocket/index.html`。页面包含 WebAssembly、绘图资源和偏心双孔板回放，文件可离线打开。浏览器对文件来源的存储策略各异，重要结果请主动导出。用固定的本地地址访问可减少来源变化造成的存档问题。

| 入口 | 操作 | 如何核对 |
| --- | --- | --- |
| 立即开始建模 | 从空白二维画布开始，绘制轮廓、设置边界、生成网格并求解 | 退出后可从「我的工程」重新打开，不改动已有算例 |
| 体验仿真算例 | 参考长板，保留端面拉应力控制，选择 10 或 5 MPa，划分网格 → 48 → 四级仿真 | 比较相同分段、相同加密选项的孔顶 S11。应力减半时应变与位移也减半 |
| 下载 Android | 下载 v0.9.0 Beta 安装包 | 安装包使用独立存储，需搭配对应版本的工作站 |
| 试算三维轴拉 | 保留示例 2,000 N，点三级求解，切换网格、剖切和点选 | 端均位移 0.003 mm，均匀轴向应力 10 MPa，总应变能 3 N·mm。只适用于所给零泊松比理想杆 |
| 偏心双孔板 | `/pocket/#replay` 或 `/pocket/?case=two-hole`，切换 12、20、32、48 并点三角形 | 构建时用公开 offset 参数运行 WASM。显示各级独立色标和单元常值 Mises，未做节点平滑。末两次位移变化 3.63% 和 1.56%，连续两级均不超过 2% 的判据未满足 |
| 原结果查看器 | 项目站根路径、独立站 `/viewer/` 及原有查询链接 | 固定的 CalculiX 悬臂梁和开孔板回放 |

双孔板外形 120 × 40 mm，圆心 (42,14) 与 (78,27) mm，半径分别 6 和 4 mm，左边约束 X、左下角约束 Y，右边 20% 至 65% 区间向右拉伸 10 MPa。等级数字来自自由二维划分器，与中心开孔板的孔弧分段定义不同。回放只嵌入坐标、连接、分级和单元等效应力，由 `pocket_replay.cjs` 在每次构建时生成。演示页没有在线计算服务。渠道与事件回归采用已有拦截测试，默认构建无外部采集。

## 把三维求解交给自己的电脑

1. 先按 [BUILD.md](BUILD.md) 构建共享资源，安装[配套 APK](RELEASE.md)，准备可用的 Gmsh、CalculiX、NumPy 和 SciPy。在工作站 Python 环境中安装 `qrcode==8.2` 可启用二维码，缺少它时仍能输入数字。在源码根目录启动。

   ```sh
   python -B tools/canvas_abc/station.py --phone-port 14828
   ```

   默认会打开电脑上的管理页。终端打印本次管理页地址、会话编号和手机端口。需要手动打开时加 `--no-open`。默认运行 120 分钟，可按 Ctrl+C 停止。若该端口在用，请换一个未占用的高端口。

2. **仅转发手机端口**。已有可信 SSH 连接时，在手机的 SSH 客户端配置本地转发，手机 `127.0.0.1:14828` 指向运行工作站那台电脑的 `127.0.0.1:14828`。保持隧道在线。手机不需要获取电脑管理页地址。工作站只监听回环，不提供自动发现、局域网明文直连、公网服务或云端算力。不要转发管理端口。没有私有连接时用浏览器本机试算，或在电脑管理页点击「在这台电脑上打开工程台」。

3. 在 Android 工程页展开「工作站连接」。扫描电脑二维码，也可选择保存在可信本地的二维码图片，或输入 `端口-12位数字`。核对端口后点「确认配对」。只有相机扫描请求相机权限，可拒绝。图片在手机解码。二维码只含版本、端口和短码，不含主机、工程或长期凭据。不要分享或留存有效二维码。

4. 打开「工作站试算 · 三维轴拉」，核对载荷、材料、固定面和求解位置，点「三级求解」。亦可进入自己的三维工程选「电脑 · Gmsh + CalculiX」或在适用模型上选「双算」。只在主动提交时传递三维网格表面、工况与任务标识。手机可查看阶段、网格级别、位移、应力、反力和能量检查。普通三维工作站任务限制 12,000 节点。登记 STEP 算例另见[操作说明](README.md)。默认不启用 Quest、AI、商业求解器或用户工程。

5. 断线后保持原工程和参数，恢复隧道，点「检查连接」。如进程退出或会话已过期，在原电脑生成新码，重新配对。展开「三维几何」，打开带「待取回」的工程 → 三维仿真 → 找回原任务。取回操作只查原任务。找不到时先确认电脑、会话、端口和工程。改模将撤下当前结果。任何未收敛结果仅供诊断。

6. 在手机「解除配对」或电脑「解除全部配对」。断网时本机只能清除自己的连接，电脑端请另行撤销。撤销或停止等待不终止运行中的计算。电脑会保留工作目录和原始文件。若服务关闭，可用 `python -B tools/canvas_abc/station.py --resume SESSION --phone-port 14828`，将 SESSION 换成原会话编号，保持原端口及原登记参数。已完成且文件完整的结果可取回。无回执的中断任务会报告失败。

### 信任边界

配对码有效 120 秒，生成新码会立即废弃旧码。每码最多尝试 6 次，只允许一个客户端成功领取。会话令牌只保存在进程内，最长 60 分钟。应用在私有存储中按端口保留随机任务分区标识，超过 24 小时后再配对会换新。标识本身不能登录，必须用新的一次性码才能恢复分区。清除应用数据、更换手机、服务器会话或手机端口可能无法找回。只与自己的可信电脑配对。

Gmsh 可用表示试划分通过，CalculiX 可用表示版本探测通过。新工况仍需实际完成求解和复核。Abaqus、MSC Nastran 和 COMSOL 只探测已配置的入口，不检查许可，不从手机启动。已检测不代表可执行或有授权。本机文字修改使用规则，已有的 Codex 通道需要独立显式配置。工作站不提供任意命令、目录浏览或外部地址代理。

## 数值与回归

中心开孔板采用相同二次三角形连接，节点坐标复核到 1e−10 mm。毛截面名义拉应力 10 MPa，材料 E = 210,000 MPa、ν = 0.3。表内为未额外局部加密、48 孔弧分段的孔顶 S11 / 毛截面应力，按各自实现提取。偏差相对 CalculiX。单一工况的偏差不能外推到其他结构或材料。

| 长 × 宽 × 厚、孔径 (mm) | WASM Kt | CalculiX Kt | 差异 | 结论 |
| --- | ---: | ---: | ---: | --- |
| 300 × 100 × 1，Ø20 | 3.152916 | 3.159660 | 0.213% | 四级偏差均在 0.5% 内 |
| 100 × 100 × 5，Ø10 | 3.086667 | 3.131175 | 1.421% | 独立对照未通过，CalculiX 边缘应变和收敛检查未通过，有限板宽校核不适用 |

复测从已构建的根目录运行，先选一个不存在的输出目录。浏览器测试使用 Playwright 和 Chrome。工作站二维码测试额外使用 Pillow、qrcode 和 zxing-cpp。

```sh
python -B tools/canvas_abc/test_pages.py
python -B tools/canvas_abc/test_dual.py
python -B tools/canvas_abc/test_pocket_metrics.py
python -B tools/canvas_abc/test_station.py --solve
python -B tools/canvas_abc/solid/test_volume.py
python -B tools/canvas_abc/solid/browser.py
python -B tools/canvas_abc/fem/workstation.py build/dual-ccx
python -B tools/canvas_abc/fem/test_jobs.py build/dual-ccx
node tools/canvas_abc/fem/test_engine.cjs build/dual-ccx
```

使用已安装同一测试包的专用空白 Android 模拟器，单独设置 ANDROID_HOME 与非默认 ANDROID_ADB_SERVER_PORT。替换下列模拟器序列号和 AVD 名称。第一条需模拟器可访问宿主回环别名，使用系统文件选择器的最近图片，强退测试应用并重新打开。第二条可在飞行模式运行。测试不主动连接真机。

```sh
python -B tools/canvas_abc/android/check_device.py emulator-5592 --avd DualQA --station --recover
python -B tools/canvas_abc/android/check_device.py emulator-5592 --avd DualQA --solid --refine
```

## English quick start

Build all preview components together. From the checkout root run `python -B tools/canvas_abc/station.py --phone-port 14828`. Privately forward Android loopback port 14828 to the same loopback port on the workstation using an existing trusted tunnel. Keep the separate control port on the computer. Open 工作站连接, scan the code or enter the displayed port and digits, then confirm. Choose 工作站试算 · 三维轴拉 and 三级求解 for a real desktop job. Check the three mesh results against 0.003 mm, 10 MPa and 3 N·mm.

Codes expire after 120 seconds or six failed guesses. Sessions last up to one hour. To reconnect after restarting the app, pair again on the same port within the 24-hour device namespace window, open the pending study under 三维几何 and choose 三维仿真 → 找回原任务. Unpair via 解除配对. Unpairing leaves existing solver jobs and local files intact. The mobile gateway supports Gmsh and CalculiX. Commercial tools are detection-only. Online trials run locally in the browser. The public two-hole replay failed its mesh convergence criterion and is diagnostic only.
