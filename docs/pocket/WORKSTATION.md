**多件纯几何 / Assembly** · [geometry28.cmd](GEOMETRY28.md) · 划分、预检及受限梁壳研究 / Meshing, checks and supported beam/shell studies.

**纯几何 / Pure geometry** · [geometry.cmd 使用说明 / Unmeshed parts](GEOMETRY27.md) · CAE 2022, STEP/STP · 仅划分 / meshing only.

# CAE Pocket 0.9.0 Beta · 工作站 / Workstation

**原生零网格 / Start unmeshed**　安装依赖后双击 mesh.cmd，选 1 创建公开底板立柱示例，选 2 准备可信副本。需自有 Abaqus/CAE 2022 许可。详见工作站包 BARE18.md。旧版下载未必包含此入口。

[Android APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk) · [工作站 ZIP](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-workstation.zip) · [在线试算](https://caepocket.cn/)

网页和手机都能独立求解开孔板和三维杆。需要用自己的求解器时，请安装 Android Beta 和电脑工作站。安装包不含商用软件、许可证、云算力或用户工程。

## 通用静力操作

在已配对的 Android 设备上打开「授权静力 · 工作站 → 零件与装配」。点带加号的模型进入通用编辑。电脑文件夹里的样例和自备件使用相同入口。文件变更后重启工作站并重新预览。建议将每个工程放在单独的专用目录。

- STEP/STP 单实体通过 Gmsh 生成 C3D4 网格，调整种子后须重选失效引用。网格 INP 支持命名部件和实例、刚体变换、节点集和单元集，单元限 C3D4、C3D8、B31、S3、S4R。选择源文件的长度单位。孤立网格沿用原单元，无种子和换型。含既有分析的文件、登记的原生 CAE 副本和 orbit 样例分别使用自己的受限入口。此处不导入其分析语义。
- 「定位」复制、平移、旋转或贴合实例。「属性」按单元集设置各向同性线弹性材料、壳厚与偏置、矩形梁尺寸及局部方向。材料库只复制本机 E、ν 和密度。实例默认值保留已有分区覆盖。重力要求所选全部单元有密度 kg/m³。
- 「条件 → 分析步」支持 1 至 8 个顺序静力步，修改步名、初始增量、前后移动或删除。步名仅作显示，求解输入使用受控序号。选择「所有步」的条件始终生效，指定步的条件只在该步生效。删除步同时删除它的专属条件，需要确认。连接跨步生效。
- 「载荷 / 支承」可选择全局或零件轴，输入带符号分量或方向向量和大小。力 N 和力矩 N·mm 在所选节点间等分，实体面压 MPa 正值向内，重力 mm/s² 选整实例或单元集。位移 mm、转角 rad 分量逐条设置。实体节点没有独立转动自由度。冲突项、断开的必要引用、缺少平移支承或无效质量输入应先修正。
- 「连接」选择从面 A 和主面 B，实体 Tie 与无摩擦硬接触限相向、重合的平面，接触允许分离和小滑移。梁壳可选刚接、铰接或运动耦合。耦合至少需要三个不共线节点，可定义全局参考点或复用已激活的参考点。几何定位本身不传力。编辑、停用或移除连接后重新检查关联条件。
- 「检查」核对区域、单位、合力及输入摘要。经工作站逐单批准后查看任务和末帧位移、合反力，梁壳还可查看转角峰值和合矩。当前通用静力入口不提供应力云图或模态。平衡合格不代表支座充分、网格收敛或实物安全。

### 可复现的网格样例

1. Bridge.inp 有两层 10 mm 立方体。将上层 E 从 200000 改为 100000 MPa，ν 保持 0。固定下层 Z−，建立上层 Z− 到下层 Z+ 的 Tie，在上层 Z+ 施加 +Z 总力 1000 N。理论端移为 0.0015 mm。可添加两步，核对三步共有载荷。
2. Wing.inp 的 SET_WEB 壳厚设为 2 mm，默认密度 7800 kg/m³，固定 SET_SUPPORT。第一步 SET_END 总力矩 +Z 25 N·mm，第二步整件重力 −Z 9810 mm/s²，第三步卸载。第二步应得到约 +0.055093 N 的 Z 向反力。
3. Angle.inp 的 SET_SKIN 壳厚设为 2 mm，SET_RIB 梁高设为 5 mm。固定 SET_BASE，为 SET_TIP 建立 U1、U2、U3 运动耦合，选「RP → 节点均心」。在 RP 施加 X 向 1000 N。节点均心与截面形心可能不同，需复核力矩。

## 安装与配对

1. 电脑使用 Windows 10/11 x64 和带 Tk、pip 的 Python 3.11–3.13。对照 Release 提供的 SHA-256，解压到短英文路径，例如 `D:\CAE-Pocket`。在解压后的工作站根目录双击 `install.cmd`，首次需联网安装 Python 依赖。不要把安装后生成的目录分享给别人。
2. 二选一启动。用 `start.cmd` 做基础连接，三维轴拉需另装 CalculiX，将 ccx 加入 PATH 或配置 `CAE_CCX_EXE`。用 `abaqus.cmd` 试下面的装配，选择本机可信的 `abq2022.bat`，选择仅用于共享的本机模型文件夹，或选「否」使用内置样例。先确认共享范围，配对设备能查看所选目录里受支持的文件。只放已确认可信的文件。请先核对软件许可。仅启动和配对不会提交商业作业。
3. 同一可信局域网内，在电脑生成两分钟有效的配对码。手机打开「工作站连接」→「扫码配对」或「从图片识别」，核对电脑，点「确认配对」。电脑核对手机设备码后允许。仅对可信设备和专用资料夹授权。离开时可在电脑解除信任。不要转发配对码、密钥或原始工作站目录。
4. 若自动选择网卡失败，在下方命令中把 auto 换成电脑的私网 IPv4。请勿转发到公网。跨网连接需自行提供受控网络。原手动私有隧道可继续用，见 [连接说明](https://github.com/Amano-Tooko/cae-lanes/blob/v0.9.0/docs/pocket/DUAL.md)。本版不提供公共中继。

## 第一次试用

- **无需商业许可**。用手机选择三维轴拉，先在本机跑三级求解，核对端部位移 0.003 mm。电脑端 Gmsh 和 CalculiX 可用时，试「工作站试算 · 三维轴拉」。
- **公开桁架**。配对 `abaqus.cmd` 后在手机选「授权静力 · 工作站」→「零件与装配」→「导入几何 · Orbit.orbit」。这是一份参数化梁壳教学装配，尺寸单位 mm，与视频中的自有项目独立。进入「截面」分别增加壳层和斜杆尺寸，再选「网格」→「轴向 4 段」，检查 96 个节点。在「约束」观察固定和 Tie 重叠导致阻止提交，再明确选择「固定安装点」。这仅是此教学件的一种支承方案。
- 打开「差异」核对参数和摘要。若只试前处理，到此为止。若有本机 Abaqus/Standard 2022 许可，可点「申请副本求解」。在电脑上**查看设置及摘要并逐单决定**。拒绝后不会计算。批准会实际占用求解器。手机查看原任务，断线后重连同一电脑查回原单，先确认原单状态再决定是否新建。版本不符或原文件改动时请重新预览。原始输入、日志和 ODB 留在电脑 jobs 目录。
- 本例支持两静力步和频率请求，按任务实际产物查位移与振型。执行成功、输出完整和工程验收是三件事。警告、未收敛和未经独立核验的结果都需复核。本例用于学习申请和取回。分层云图需要受支持的分区研究及相应输出。演示工程及其结果不随包提供。

## 自己的模型

把可信文件的**副本**单独放在一个目录。该站点的已配对设备可浏览目录内所有受支持模型。关闭其他启动窗口，在工作站根目录的 PowerShell 中运行下列命令，把路径替换为实际路径。不要让他人写入启动器或登记目录。

```powershell
$env:PYTHONPATH=(Get-Location).Path
New-Item -ItemType Directory -Force jobs | Out-Null
.\.venv\Scripts\python.exe -B tools/canvas_abc/remote_station.py --lan auto --parts D:\Parts --axial-root (Resolve-Path jobs).Path --abaqus-bat D:\SIMULIA\Commands\abq2022.bat
```

- STEP 只接受可安全转换并划网格的单实体。已有网格 INP 可按支持的部件和装配子集读取。孤立网格不能还原为原生几何。含分析步的 INP 先审查，只有支持的静力或梁壳多步语义可申请计算。单个登记文件不超过 8 MB。外部引用、未支持关键字、错误连接和歧义区域不可提交。手机不能上传脚本或选择命令。COMSOL 和 MSC Nastran 接口仅限单独配置的轴拉工况，不能接收此装配。
- **可选原生 CAE 副本编辑（实验性，仅前处理）**。仅适合 Abaqus/CAE 2022 可读取、已有网格和命名区域的多件梁壳装配，要求能识别截面及连接、两个重力载荷和单一完整固定集。使用可信本地副本和全新目录。登记会调用本机 CAE 并写出输入，需相应许可。拒绝不满足条件的模型。不要对任意下载文件执行此步骤。

```powershell
.\.venv\Scripts\python.exe -B tools/canvas_abc/edge_review14.py D:\Parts\native09 --enroll --source D:\Copies\model.cae --cae D:\SIMULIA\Commands\abq2022.bat
```

在上面的工作站命令后加 `--native-copy`，从「原生几何 · 工作副本」进入。一次登记供单台绑定设备编辑。用独立副本演练实例定位、属性、重力、支承及连接，保存后回读导出的 INP。独立选边加密需由电脑在同一工具中先查看请求摘要，再用 `--cae` 和 `--approve` 加完整摘要批准。选边重划基于登记时的几何，不能把其他未合并的编辑视为已经重划。此入口不自动提交求解，也不会调用旧结果。新开工程请重新登记到空目录。

## English quick start

Use a trusted Windows x64 PC with Python 3.11–3.13, pip and Tk. Verify the downloaded hashes, extract to a short ASCII path and run **install.cmd**. The first run installs dependencies online. **start.cmd** enables the LAN station. The remote bar needs a separate CalculiX installation. For the frame use **abaqus.cmd** and select your licensed local abq2022.bat. Select a dedicated, trusted local model directory or choose No for examples. Review all supported files before sharing. In Android, open Workstation setup, scan the PC code within two minutes, confirm and approve the matching phone on the PC. Revoke devices when no longer needed. Keep the working folder private.

For general statics open **Licensed statics · PC → Parts and assembly** and add a STEP solid or a mesh-only INP. Try **+ Bridge.inp**. Halve E in the upper cube, fix the bottom face, tie the lower face of the upper cube to the top face of the lower cube and apply 1000 N in +Z to the top. Expect 0.0015 mm. Under **BC** add up to eight static steps, edit the initial increment or reorder steps. Per-step loads follow their step. Each connection applies across steps. Try **Angle.inp** for beam and shell assignments, a kinematic RP on SET_TIP and an RP force. **Wing.inp** includes separate beam and shell regions. Gravity needs density in kg/m³ and acceleration in mm/s². Solid pressure acts inward when positive. Reviewed solves return displacement fields and reaction summaries. Verify supports and convergence separately. Mesh-only parts cannot be remeshed. Existing analysis decks and native CAE copies have separate, limited workflows.

Open **Licensed statics · PC → Parts and assembly → Geometry · Orbit.orbit**. Change the section, choose four axial segments under Mesh and inspect 96 nodes. Under BC inspect the blocked Tie overlap, then select the fixed mounting point for this example. Review the changes before requesting a solve. Each commercial run requires separate approval. Reconnect to the original task after an interruption. Check the job state and warnings independently of numerical acceptance. Raw files stay on the PC.

The commands above register trusted local copies for supported single-solid STEP, mesh INP and restricted self-contained analysis inputs. Native CAE registration is experimental, for a narrow class of already meshed beam/shell assemblies with two gravity loads. It supports pre-processing and export only. Private models, diagnostic approvals, historical fields and licenses are excluded. The web app runs the local examples without a PC. No public relay is supplied.


## 已有梁壳分析的装配副本 / Enrolled assembly studies

Windows 工作站使用本机已许可 Abaqus/CAE 2022 与 Standard 2022。安装后可双击 `enroll.cmd`，依次选择可信的 abq2022.bat、已检查的 .cae 工作副本和软件目录外的空英文目录。核对输入指纹，点「确认登记」。也可在解压目录的 PowerShell 中执行以下等效登记命令。只用经过检查的独立 CAE 副本和空的模型目录。全程使用 mm、N、s、t、MPa。

Use a trusted, already meshed, single-model CAE 2022 copy. Choose a new, dedicated local folder and an ASCII path. Run from the installed station kit. These examples use a placeholder launcher and folder.

```powershell
$env:PYTHONPATH = (Get-Location).Path
$launcher = 'D:\SIMULIA\Commands\abq2022.bat'
$folder = 'D:\PocketStudy\parts'
New-Item -ItemType Directory -Path $folder
.\.venv\Scripts\python.exe -B tools/canvas_abc/edge_review14.py "$folder/native09" --source D:/PocketStudy/model.cae --cae $launcher --enroll
```

1. 电脑打开 `abaqus.cmd`，选择求解器和该模型目录，允许编辑登记副本。首次选择仅编辑。手机配对后进入 **授权静力 · 工作站 → 零件与装配 → 原生几何 · 工作副本**。默认用代号显示，点「看名称」核对实际名称。演示录屏时请保护设备和工程信息。
2. 拆分部件、按源变换建实例。平移与旋转用于定位检查，恢复基准后才能写回。可以试改截面、材料和铺层角，预览整域重力、固定范围、Tie 调整及运动耦合自由度。按原配对检查，不能交换未验证的主从面。支承删减仅供已确认的诊断场景使用。
3. 局部直梁加密单独生成预览副本。还原属性后选择边，申请加密。电脑运行下方第一条命令，核对边、段数和指纹，再运行第二条并填入实际指纹。依赖球选的模型需按设计依据提供 `--rp-radius`（mm），所有源节点集必须逐成员重现。手机再点同一边的申请按钮取回结果。预览尚未采用。若要用此网格，点「采用局部网格」，检查节点、单元、区域、支承和连接，再赋属性、复核冲突并保存。每个独立登记只接受一条边的一次重划。切换前需先还原试改，切换后先前的授权摘要不适用。加密后实例位置锁定。若需对比原网格，先还原编辑，再点「切回原网格」。
4. 保存后的输入位于 `native09/editor/<SHA256>.inp`，从核对页查看摘要。由工作站操作者独立审查完整文件、单位、材料、质量、约束与载荷。在无运行任务时重开同一工作站，选择已核对的文件锁定摘要，重入原副本，打开核对页确认显示的当前网格、总单元数和完整输入摘要。仅精确匹配的合规输入可申请，工作站还须逐单批准。回执丢失只查任务列表。修改副本后，历史结果仍属于原单。
5. 位移取静力步末帧，Mises 为各单元已输出积分点和截面点的最大值。未报告的单元没有应力颜色。振型显示相对幅值。网格初筛与 Abaqus 实报分列。DAT 总质量乘重力所得合力受打印精度影响。即使计算完成，仍须核对平衡、材料适用性、约束警告与网格收敛。

```powershell
.\.venv\Scripts\python.exe -B tools/canvas_abc/edge_review14.py "$folder/native09"
.\.venv\Scripts\python.exe -B tools/canvas_abc/edge_review14.py "$folder/native09" --cae $launcher --approve "REPLACE_WITH_REQUEST_DIGEST"
```

Choose **Licensed statics → Parts and assembly → Native CAE · copy** after pairing. Inspect and restore placements before saving. Use `enroll.cmd` for a trusted copy and an empty local folder. For a straight B31 edge request ×2 refinement and have the operator review the seed and regenerate the mesh. Choose **Use refined mesh** explicitly to start a fresh draft on it. Recheck sets, constraints and links. Reset trial edits before switching meshes. One edge per enrollment. Pin the exact reviewed INP at workstation startup. Reopen, check the active mesh and element count, then approve the individual request on the PC. On disconnect reopen the original job. The client shows static displacements, reported integration-point Mises envelopes, relative mode shapes and distortion locations. No automatic engineering acceptance.

Scope is limited to the supported CAE export profile. It includes multiple parts with named regions, B31 circular or uniform box beams, S3/S4R shells, supported layups, one original encastre, global gravity in 1–8 linear static steps followed by a frequency request of up to 20 modes. Use preselected field output including U, RF and S for statics. An enrolled straight beam edge is required. Only fully constrained kinematic pairs and adjustment-enabled ties can be submitted in this profile. Contact, arbitrary changes to connectivity, orphan-mesh remeshing and external input references are excluded. Use a fresh enrollment directory for a different binding or independent study.

### 平衡复核 / Force check

在「本轮结果 → 警告」并列检查按输入分量直接计算和把方向向量单位化后的两种合力残差。DAT 的总质量仅保留打印精度。详情中的误差尺度按末位四舍五入估算，不能代替独立质量积分。两种口径必须同时小于 0.01 N 才通过这一项。分歧、警告和未验证收敛均需审查。历史记录保持原判定，旧结果若没有并列数据会明确提示。不能用不同网格的结果代替当前网格结果。

**This run → Warnings** compares the supplied vector and its unit direction. The half-last-digit estimate for printed mass assumes rounding to nearest. It never changes the strict 0.01 N threshold. A discrepancy blocks acceptance. A balanced resultant alone cannot certify the design. Legacy receipts retain their original verdict.
