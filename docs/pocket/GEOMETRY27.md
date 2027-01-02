# 纯几何前处理 / Pure geometry

1. 安装工作站依赖后运行 geometry.cmd，选 1 生成公开样件，或选 2 登记可信文件。输入本机 abq2022.bat 的完整路径和独立英文目录（样件需要空目录，放在包外）。逐次核对文件、单位和摘要，按提示确认。源文件保留在电脑。
2. 打开 abaqus.cmd，选择自己的上述目录，允许纯几何。完成设备配对。手机走工作站 → 授权静力 → 零件与装配 → 纯几何。选取点、边、面、体查看区域，拖动旋转。选整件，填写材料和截面，选择全局尺寸及类型，确认赋予并划分。默认值仅供样例。
3. 电脑另开 geometry.cmd 选 3，同一启动器及目录，逐项核对请求后确认。手机点取回。修改尺寸重新申请时旧映射停用。原配对设备可重开。每件每设备最多 20 轮。工作站 geometry27 下按源摘要、设备与轮次保存 Mesh.cae、Mesh.inp 和 mesh.json。中断后如已写 started 无回执，先检查本机日志，勿重复执行。
4. 几何单位 mm，弹性模量 MPa，密度 kg/m³ 转为 t/mm³。每个文件 32 MB 以内，一个未装配、无网格、无集合和预设属性或条件的三维可变形零件。支持单凸直边平面体 C3D4、单凸平壳 S3（四边可选 S4R）、单直杆 B31 圆形截面。STEP/STP 仅毫米单实体。上限 100 顶点、180 边、20000 节点和 40000 单元。仅整件赋予和全局重划，边界选取用于检查。最小长度、面积或体积仅为初筛。无局部加密、分析或求解。手机不能上传原生文件或命令。

## English
Run geometry.cmd after setup. Use 1 to generate examples in an empty ASCII directory outside the kit, or 2 for a trusted local file. Supply the licensed abq2022.bat path. Check units and hashes. Open abaqus.cmd with this directory, allow geometry, pair and open Workstation → Authorized statics → Parts and assembly → Geometry. Drag to rotate, inspect topology, select Whole, edit the sample properties and submit. Review each request separately on the PC via geometry.cmd option 3 and the same directory. Load on the phone. Remeshing invalidates old mappings. Inspect local logs before any action on an interrupted run. Outputs remain under geometry27 by source, device and run.

One clean deformable part in mm per file, no assembly, mesh, sets, properties or analysis. Convex planar solids (C3D4), single convex shells (S3 or four-sided S4R), straight circular beams (B31). STEP only for one millimetre solid. E in MPa, density in kg/m³. Global seed and one domain. Minimum element measure is a screening metric only. No phone file upload, local refinement or solving.
