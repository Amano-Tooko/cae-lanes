# 原生装配从零网格开始

这个入口用在受信任的 Abaqus/CAE 2022 梁壳装配副本。电脑保留登记时的有网格版本，只用来核对部件、属性、区域和连接。手机工作副本在 CAE 里删除各部件网格，停用实例、截面分配与铺层并另存。重新打开后校验每件节点和单元数均为零。手机开始时展示登记的几何边线。装配按登记位置恢复，属性按部件逐组恢复。整体划分使用登记的全局及已有边种子。完成后可以在原装配编辑器查区域、暂改属性、沿直梁边申请加密和预览已支持的边界条件。

## 范围

- 需要现有经检查的单模型 MDB、从属实例和可划分的原生几何。保留装配、截面、方向、铺层、集合和工况的登记信息。手机不直接上传或执行文件。仅有 STEP、孤立 INP、从未赋属性的独立零件、包含实体单元的模型和已有停用属性的工程均不适用。
- 初始检查限制文件至 80,000,000 字节、2–64 部件、至多 256 实例，每件最多 5,000 条边。仍须满足装配编辑器对梁壳、分析步、连接、引用、可编辑区域与预览传输量的限制。没有为任意几何推断装配关系或边界条件。
- 重建球选节点集须由操作者给出有设计依据的半径，并通过原始成员校验。无依据、空集、实例位置或属性漂移、区域丢失、无法回读的网格均按失败处理。相同名称不足以证明引用正确。
- 电脑有 Abaqus/CAE 2022 且有可用许可时才能运行预处理。手机只发结构化分步选择。每个工作目录只接收一个配对绑定的一个整体划分请求。禁止复用失败或被修改的输出目录。
- 这个流程在 CAE 中使用 writeInput，不调度 Standard 作业。工作站锁定输入、配对和逐单审批仍独立生效。未批准的副本只能核对。改网格、改支承后须重查相应引用和输入摘要，不能沿用其他作业的结果。

## 保存与恢复

每一步从同一配对设备重新打开时，以电脑上最后保存成功的进度为准。工作站在专用本地可写目录内使用独立临时文件和原子替换。selection.lock 是用于协调访问的空文件，文件存在不表示有人占用。不要手动移除它，也不要用临时文件覆盖 selection.json。不同工作站进程打开同一副本时，仍要重新核对设备和进度。旧进度操作会被拒绝。

若文件短暂被其他程序占用，工作站仅在 Windows 上对文件发布操作做有限重试。持续被拒绝时保留上一次成功保存的版本。在电脑检查目录权限、关闭占用文件的程序，再在同一设备返回、重开并核对进度。若已显示待划分，查回原请求，不要重复创建。应用不因保存重试而启动网格划分、批准或求解。此保护限本机受支持的文件系统，不能替代工程备份。

## 双击 mesh.cmd / Start unmeshed

先在英文路径解压并运行 install.cmd。mesh.cmd 是工作站上的前处理工具。每次粘贴本机可信 abq2022.bat 的完整路径。选择现有可写的独立空英文目录，避免特殊符号。不在安装目录内存放模型。按提示核对本轮 SHA256 和操作范围，输入末八位确认，回车取消。失败先核对日志，禁止覆盖或复用异常目录。不要把未经核查的模型交给 CAE。

1. 选 1 生成公开样例。通过两次确认，分别在 example 下创建 Bracket.cae，在 library 下登记并生成零网格副本。底板 80×40×2 mm，立柱长 40 mm，B31 与 S4R，立柱底端 Tie 至板面，左边固定。全局种子 5 mm。静力重力与四阶频率只作随附定义，未运行求解。自有合规副本改选 2，模型库就是所选空目录，球选参数按设计依据提供。
2. 双击 abaqus.cmd，选择自己的目录。样例务必选择上一步的 library 子目录，启用副本编辑，初次只做前处理，无需允许新研究求解。保持工作站开启并配对。手机操作见下方。样例按顺序导入两件、恢复两个实例和两个分区属性、申请整体划分。
3. 再开 mesh.cmd 选 3，输入同一个 library 路径，逐项核对来源、绑定、分区和本轮请求后才确认。手机取回网格，样例应有 162 节点、136 单元。重复查看成功的同一请求只显示现有摘要。
4. 可选直梁边申请加密，在 mesh.cmd 选 4 核查端点和分段数，再确认。手机核对网格并决定是否采用。未决引用须重新核对。求解需要独立授权，不在本工具内。

Windows x64 with licensed Abaqus/CAE 2022. Run install.cmd and mesh.cmd. Choose 1 for a new plate/post example or 2 for a trusted supported assembly. Review fingerprints on the PC. Open abaqus.cmd with the resulting library and enable editing. Pair the phone, open Parts and assembly → Native CAE · start unmeshed. Restore parts, instances and assignments. After requesting a mesh, review it with option 3, then load it on the phone. Option 4 reviews a separate straight beam refinement request. No solver submission.

## 命令行操作

从工作站包根目录进入已安装依赖的 Python 环境，以下用 PowerShell 的变量表示操作员在本机选择的值。$library 是专用空目录的绝对 ASCII 路径，$source 是已隔离且经检查的本地 .cae，$launcher 是本机 abq2022.bat 的绝对路径。所有步骤都在本机运行。先确认文件及目录权限，不在共享或同步目录中存放工程。

1. 电脑准备无网格副本。示例中涉及球选，$radiusMm 是经核对的半径。不需要球选时省略该参数。

   ```powershell
   $scripts = 'tools/canvas_abc'
   python -B "$scripts/bare18.py" $library --prepare $source --cae $launcher --rp-radius $radiusMm
   ```

2. 电脑在原工作站启动器选择专用模型目录并允许编辑登记副本。手机配对后选「工作站连接 → 授权静力 · 工作站 → 零件与装配 → 原生几何 · 从零网格开始」。逐件导入，按顺序恢复实例与分区属性，点「申请整体划分」。可退回并重新进入继续。请求期间不要换绑定。
3. 电脑查看对应请求，核对 manifest.json、inventory.json、request.json 以及来源与范围。用第一条命令输出的本次请求摘要填入 $request，确认后运行第二条命令。CAE 执行恢复、划分与写出，校验前后属性、区域和拓扑。手机再点「取回整体网格」。

   ```powershell
   python -B "$scripts/bare18.py" $library
   python -B "$scripts/bare18.py" $library --generate $request --cae $launcher
   ```

4. 在「加密」选直梁边，点「申请局部加密 ×2」。电脑第一条命令只读显示选边、长度、分段数和摘要。核对后以新摘要 $edgeRequest 手工启动局部重划。回到手机再查同一请求，对照前后网格并明确选择是否采用。需要先还原临时属性编辑。如重划后需要复核支承与连接，回「载荷」「连接」「核对」逐项查看。应独立核对编辑器生成的 INP 与审核对象。

   ```powershell
   $native = Join-Path $library native09
   python -B "$scripts/edge_review14.py" $native
   python -B "$scripts/edge_review14.py" $native --approve $edgeRequest --cae $launcher
   python -B "$scripts/quality18.py" $inputCopy
   ```

5. 核对页的四节点壳中心角检查直接使用当前网格，取双线性映射中心两切向间的锐角。小于 45° 时列出实例、单元和角度，选「定位」高亮。范围取自 Abaqus 2022 DAT 的 45°–135° 提示。这与基础网格检查、求解器实际报告、收敛和工程验收分别记录。几何初筛不能据此判定通过。

## 不调用商软的回归

在 tools/canvas_abc 下执行。浏览器用本机 Edge、Playwright 和内存中的异构测试数据。测试不连接设备或外部服务。

```powershell
python -B -m unittest test_bare18 test_gravity test_mesh_selection test_registered_analysis
python -B bare_browser.py
```
