# CAE Pocket · Quest 任务中心 / Quest task center

可选。需要 Android、配套工作站和另行安装的 Pocket v1 适配器。静态网页无此入口。手机无需安装 Node。

## 在手机提交和取回

1. 按下方说明启动电脑上的隔离服务，再按[配对指南](DUAL.md)建立私有隧道，只转发工作站的手机端口。手机打开「工作站连接」，输入电脑显示的一次性配对码并确认。没有自动公网直连。
2. 若工作站报告 CalculiX 可用并提供 `plate-hole`，首页会出现「工作站任务」。点击「新建开孔板」或打开原中心孔板工程。检查几何、材料和控制量。单端合力等于毛截面拉应力 × 全宽 × 厚度，单位为 N、MPa 和 mm。对称模型施加一半单端合力。
3. 从「设计」选择「直连工作站」或「确认并交给 Quest」。后者在「任务 → Quest 任务中心」显示提交、求解、复核三步和失败原因。先持久化工程、版本、请求编号，再发送。相同版本重复点击只查原任务。只在主动提交时发送参数。
4. 隧道中断时先恢复原隧道，再检查原连接或点「找回原任务」。丢失首次响应时，客户端按工程、版本和请求编号查询。不会自动重提、重试求解或改走直连。仅当前配对代次有效，重新配对、令牌到期、工作站重启后无法领回旧任务。改模产生新版本，迟到结果不能写入。撤销配对不等于取消已启动的求解，已保存的本地版本及报告可留档。
5. 在结果卡点「回到工程并算本机云图」。本机按相同输入运行 WASM，显示本机云图，并与工作站的四级数值对照。已算过可直接返回工程结果。远端回传经筛选的报告，原始场和日志留在电脑。诊断工况也能看图，不授予通过结论。

## 试验范围和数值口径

当前 v1 仅支持中心圆孔、单向拉伸的四分之一平面应力板。孔弧分段为 6、12、24、48。计算完成与验收独立。工作站重读网格与原始结果，沿用 `plate.assess(..., .003)`，检查网格、反力、收敛、适用的有限板宽参考及边缘应变等。本机与工作站在每一级比较毛截面 Kt，相对差均须 ≤ 0.5%，且两侧全部必要检查通过。应力取孔顶 S11，区别于全场积分点峰值。

- 参考长板 300 × 100 × 1，孔径 20，E = 210000，ν = 0.3，10 MPa。48 段的 CalculiX 孔顶约 31.5966 MPa，本机约 31.529 MPa。工作站通过，双重复核通过。
- 方板 100 × 100 × 5，孔径 10，其余不变。约 31.3118 MPa。求解完成，网格未收敛、孔边应变检查失败，长板参考不适用。只作诊断，不能据此确认设计安全。
- 三维轴拉仍使用已有工作站直连。当前 Quest 适配器未声明三维能力。执行失败、验收失败、缺少参考和中断待核实有不同提示。

## Isolated setup

This development feature needs a matching test APK, the workstation in this tree, and a reviewed Quest checkout with `lib/pocket_quest.py` and `examples/pocket-quest/sandbox.mjs`. Start from the shared assets and Android prerequisites in [BUILD.md](BUILD.md). Prepare the pinned scanner dependency first. Use Python 3.10+, Node supported by Quest and a working CalculiX installation discoverable by the workstation Python process. Keep the private lab directory on the workstation.

In an isolated PowerShell session set `$Q` to that checkout. Run the sandbox and leave it open.

```powershell
node "$Q/examples/pocket-quest/sandbox.mjs"
```

In a separate PowerShell session at the CAE root, set `$Q` again. Use the sandbox's printed `quest_home` and integer `port` for `$HomeQ` and `$PortQ`. Do not use the temporary data root in place of the service home.

```powershell
$env:PYTHONPATH = "$Q/lib" + [IO.Path]::PathSeparator + $env:PYTHONPATH
python -B tools/canvas_abc/station.py --phone-port 14828 --pocket-quest-home "$HomeQ" --pocket-quest-port $PortQ
```

Only forward the phone port via an existing private tunnel. Keep the management port, Quest service and token on the PC. Do not combine this with legacy job dispatch options. The mobile bridge accepts only authenticated requests for capabilities, submit, list, get and result. It derives the binding from the live pairing and checks it again before returning the reply. It accepts no shell commands or user-selected paths. If the adapter or solver is unavailable the app can continue offline.

Pair in **Workstation connection**. Under **Workstation task**, create a plate or open your existing plate design. Choose direct or Quest submission. Open **Tasks → Quest task center** to retrieve the original job after a network interruption, inspect solver and verification states, and select **Solve locally & compare**. A completed job can fail numerical checks. A new pairing cannot recover an old job.
