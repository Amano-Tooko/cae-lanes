# 多件装配 / Geometry assembly

**单位 mm、N、MPa，密度输入 kg/m³。** 需要本机已许可的 Abaqus/CAE 2022。手机不上传文件。单件入口 geometry.cmd 保留。

1. 安装工作站后运行 geometry28.cmd，选择 1 在包外新建的空英文目录生成合成零件，或 2 逐件登记电脑已核对的可信原件。输入 abq2022.bat 和目录的绝对路径，逐项核对来源和摘要。完成登记后重启 abaqus.cmd，选自己的这个目录、允许装配编辑并配对。不要混用其他装配目录。
2. 手机打开工作站 → 授权静力 → 零件与装配 → 纯几何 · 多件装配。添加 Panel.cae，属性中选面，分别赋壳厚或铺层，填充未赋区。添加 Rail.cae，赋圆梁半径及局部方向，定位时 Y 平移 15 mm，应用位置。可点选两件的点、边或面，用设基准和中心对齐平移。旋转为先绕原点单位轴、再平移。隐藏只影响显示。
3. 连接中选 Rail 边 1 为从边、Panel 面 1 为主面，添加 Tie。Panel 边 3 选作运动耦合区域，输入全局 RP 与自由度后创建。网格中选 Panel 边 1，局部尺寸小于全局尺寸，加密选边。界面编号从 1 开始。变更拓扑后须重选。种子会影响相邻区域。
4. 保存后原配对可取回。选择仅划分检查或划分并导出。电脑另开 geometry28.cmd 选 3，核对每单和摘要，完成后手机取回。审核中不可覆盖。若中断并有 started 无回执请核对本机日志，禁止重复执行。每设备写入前应检查版本及资源限额。记录在 geometry28 下按设备与版本隔离，各实例独立网格，成功导出为 Assembly.inp。改动后先前网格不再适用。仅划分不检查实际连接投影、不生成输入。
5. 一个文件一个未网格、未装配、无集合、属性或条件的三维可变形零件。最多 16 文件、12 实例。CAE 支持单体 C3D4、分区单环壳 S3、直线分段圆梁 B31。实测曲面为分成两半的开放圆筒，不保证任意曲率或开孔、多环、封头。STEP/STP 限毫米单实体直边平面 BREP，不读 STEP 总装。壳可选各向同性铺层或正交层片。各向同性层不具有方向刚度。
6. 导出限单件或 Tie 连通梁壳网络。主壳面 SPOS、从边节点投影至三角形中面，容差 0.00001 mm，不调整；非贴合或多义拒绝。RP 区域为壳面、壳边或梁边，运动耦合可选 1–6 自由度。禁止同节点多从属。实体连接与接触不开放。最小单元量仅做退化初筛。Abaqus/CAE 再导入节点型表面会提示转为节点集，不能据此保证再次导出无损。保留原始 INP。

## English

Use geometry28.cmd with a licensed local abq2022.bat and a separate ASCII directory. Option 1 creates unmeshed samples in an empty folder. Option 2 registers trusted parts individually. Restart abaqus.cmd, choose this folder, enable editing, pair and open Parts and assembly → Geometry · Assembly. Place instances, assign sections and seeds, save and request a mesh. Review each request on the computer via option 3 and load the result on the same device. Mesh-only allows disconnected parts without checking projection or writing an input deck. Export requires a single part or a connected shell and beam Tie network. Only a reviewed beam/shell export can proceed to a study.

One clean 3D deformable part per file. CAE supports straight B31 segments, simple single-loop S3 faces including a partitioned cylinder and single C3D4 solids. STEP is restricted to one planar millimetre solid. Choose isotropic layers or orthotropic LAMINA plies. One material per region or layer. Units mm, MPa and kg/m³. Ties use node-to-shell midsurface projection without adjustment, 1e-5 mm tolerance. RP uses kinematic coupling. The CAE reader may replace node surfaces with sets. Keep the exported INP.

## 正交层片 / Orthotropic laminae

属性 → 选壳面 → 正交层片。底层在前。展开每层正交材料，输入 E1、E2、ν12、G12、G13、G23（弹性模量与剪切模量为 MPa）和密度 kg/m³。每层独立设置厚度 mm 及角度 °。各值为合成示例，请按材料数据修改。零度轴按零件局部坐标输入，投影到各三角形表面，应避免与任何单元法向平行。本功能导出 *Elastic, type=LAMINA 和壳截面方向，不能替代三维正交工程常数。圆梁的局部方向不可平行梁轴。

可用几何样件 Tank 与 Post 检查。创建 Tank，给面 1 赋正交层片，零度轴 Z，面 2 赋壳厚。复用 Tank，X 平移 36。创建 Post，在 X 平移 −18，梁截面方向 X。以第一件面 1 连接第二件边 3，以第一件面 2 连接第三件边 1，第二件边 1 设置运动耦合。选边后改局部尺寸，保存、划分、取回。这里的两个圆筒相切，Tie 仅连接选中的母线。此例是前处理检查，不是容器设计或接触模型。混有实体的多件工程只能预览网格。

For each shell face choose Orthotropic layup and expand each ply to edit the six plane-stress constants and density. Set a local zero-degree direction that projects onto every facet. Enter the stack from bottom to top. Validate all sample defaults. LAMINA is a plane-stress law. The tangent cylinders and axial post are a preprocessing exercise with selected line ties only.

## 从网格进入研究

新版工作站请使用新目录。旧目录带有当时的处理程序摘要，请保留旧包和原目录，不要在原目录替换程序或复制审批。电脑通过 abaqus.cmd 明确允许梁壳研究后，每次求解仍需单独核对。拒绝时仍可导出。

- 选项 4 可从一个可信的、本地零网格梁壳 CAE 副本提取独立部件。另选空的私有暂存目录。程序经 ACIS 重建几何，检查顶点、边、面的一一对应。无法确认时请停止。提取不沿用姿态、材料、截面、集合、连接或工况，不检查设计等价性。人工复核后只将选定 Part 文件用选项 2 登记到另一空目录。
- 在属性中选择壳面或独立梁线。选直壳边时可添加共节点梁，程序按已核验的壳网格边链生成 B31，保留端点顺序。箱形截面按 Abaqus BOX 顺序输入 a、b、t1 至 t4（mm），壁厚须小于短边的一半。仅支持直线梁、有限的分区壳和两闭环平移带状面，不支持随意多孔面。混合单件启用 B31 和 S3，最小量显示仅针对壳三角形，梁另检退化与连通。
- 网格 → 划分并导出 → 电脑选项 3 → 手机取回 → 新建研究 → 保留连接。连接只在几何页修改，改后重新划分。静力步中设置支承和载荷，集中力是每节点值。预览导出 → 配置分析与输出 → 选择可选阶数 → 检查并预览 → 导出 INP 到电脑 → 申请电脑逐单批准。核对设备、文件、摘要与假设后再决定。断线请查询原任务。详见 STUDIES20.md。
- 复验板梁例保持 Rail 的 Y 为 0，连接 Panel 面 1 和 Rail 边 1，不建 RP。两个零件均用 7 mm 种子，Panel 边 3 与 Rail 边 1 加密到 3.5 mm。分析页选择集合时看高亮，集合从 EDGE0 编号。固定 Panel 的 EDGE5，向 EDGE2 各节点施加 Y 向 −10 N。复验圆杆另建工程，长度 60 mm，半径 2 mm，弹性模量 70000 MPa，一端固定，另一端轴拉 100 N。

## Reviewed studies

Use a fresh library with the matching workstation. Keep old libraries and their original packages separate. Option 4 extracts geometry only from an unmeshed local CAE copy. Check the part mappings before registering the selected files in another directory. Placements and analysis data do not transfer. Select a straight shell edge in Assign to add a shared-node B31 stringer. BOX dimensions follow Abaqus input order. After mesh approval, load the beam/shell export, choose Study, keep the assembly links and define new loads and restraints. Changing links requires a new mesh. Enable study requests explicitly, check the locked file and approve each job on the workstation. Recover interrupted requests through the task list. No design approval is implied.

## 姿态与属性复核

使用新目录。工作站 geometry28.cmd 依次选 4 拆件、2 分别登记到另一空库、5 输入同一登记库和拆件的 extraction 目录，核对实例与摘要。只在工作副本中临时恢复受抑制的实例。选项 5 会列出这些实例，请先确认是否需要全部恢复。手机空装配选择“载入登记姿态”，只创建实例及姿态。已有手工建件入口仍可用。几何标志点逐个比对，误差必须小于 0.00001 mm。姿态校验不证明连接等价。

选壳面 → 属性 → 正交层片 → 展开材料 → 三维工程常数。明确输入 E3、ν13、ν23，模量单位 MPa。非结构质量按实例单独输入 kg，勾选一个或多个壳区，按体积比例分配。新建研究前检查实际网格成员、方向和质量。不要把质量重复加入材料密度。

### 网格与连接

在网格页选择 S3 或 S4R + S3。后者使用 Abaqus/CAE 自由四边形优先算法，可在过渡区产生三角形。四边形保留原连接顺序写回。角点法向、面积和边链用于提前排查，不能代替求解器的质量诊断。

在连接页选主面与从边，展开“主面组合”补选同一实例的壳面并设置 SPOS 或 SNEG。勾选调整时使用求解器默认 Tie 设置。提交前仍核对每个从节点的投影。对非平面四边形使用对角线剖分初筛，无法唯一定位时拒绝导出。

在目标实例上创建运动耦合时，勾选“整实例球选”可按全局 RP 坐标和半径重新确定节点。球选包含整个实例内满足距离的节点，范围不局限于当前面。旋转耦合球选至少需三个不共线节点，落在球面容差带的节点须人工复核。用已有节点控制时先在定位页设置另一实例顶点为基准。两个独立 RP 同坐标且都使用全部六自由度时，创建第二个可勾选 Tie，两个实例必须不同。更改几何或连接后必须重新划分。

Register the extracted parts separately, review placements with option 5 and load them into an empty assembly. Review previously suppressed instances before confirming. Check individual shell normal signs, ply axes, beam directions, mass regions and every regenerated connection before approving a study. The geometry workflow does not transfer legacy assignments or results. A quad-dominated mesh can contain S3 transitions. Surface projection is a screening check only.

### Discrete shell orientation (preprocessing only)

Under Properties → Orthotropic layup, expand Discrete, enable it, choose
normal faces and select one or more straight reference edges in their union.
Review primary reversal and face-normal flip separately. Assigning a group
replaces layup values for all its selected faces after confirmation. Reassign
the complete group if membership changes. Partial or inconsistent bindings
are blocked. The single-vector path above remains available.

The station uses Abaqus/CAE 2022 to regenerate element directions on the new
mesh. Only direction data from the temporary measurement model is used.
The purple tip points along axis 1. Review the element distribution in the
export for all six components. Mesh review alone does not enable job submission. This preview requires matching station and client versions.

## 分区研究与云图 / Regional studies and contours

在电脑允许新研究后，配对设备可在支持的梁壳模型上检查分区支承、连接和自由度。请先复核重划后的成员。冲突必须明确处理，排除自由度可能改变实际支承。把诊断另存后，核实差异，选择「从已存诊断另建研究」。锁定选区后，只有通过独立检查的研究才可申请。电脑核对来源、输入及资源后逐单决定。未知状态先查原任务，切勿重复计算。旧的只读预览与仅导出的副本不能直接提交。

在有分场数据的任务中打开「云图与数值表」。静力合位移 |U| 单位为 mm。振型的 |U| 除以同阶显示节点的最大模长，得到 0–1 的相对振幅。分量保留正负号。选 S11 时逐级选实例、分区及截面点。层号与截面点编号含义不同。应力按单元着色，不跨区、跨层平均。点击「连续」可切换 12 色阶。绝对峰值保留符号，「全貌」返回当前选区，「整模」回到整件位移。仅请求 S 的研究不提供应变。求解结束仍须检查原生警告、力平衡和网格收敛。

For supported regional beam/shell models, review regenerated sets, connections, support DOFs and any exclusions. Excluding a DOF can change the physical support. Save a separate review, create a study from that review and inspect the pinned selections and exact input. The PC operator decides each request individually. If a connection fails, reopen the same task before taking further action. Export-only revisions stay read-only.

Open Contours and table on a compatible job. Static |U| is in mm. Modal |U| is a relative amplitude normalized by the maximum displayed nodal magnitude in that mode. Select signed components or choose S11 by instance, region and section point. Stress samples stay separate across elements and plies. Toggle smooth or 12-band colors. Inspect warnings, balance and convergence independently.
