# 网格细化示例：gmsh 粗网格 → PanaParaMesher 并行细化

整机 STEP（十字板框架 140×160×396，75 个实体）→ gmsh OCC 粗四面体 → PanaParaMesher（大连理工大学，LGPL）并行细化。

| 步骤 | 结果 | 用时 |
|---|---|---|
| gmsh 读 STEP、生成粗四面体（Lmax=19.8 mm = 包围盒 396/20） | 75 体 / 9688 节点 / **24193 个 C3D4** | 4.1 s |
| PanaParaMesher 细化 1 级（4 核 / 4 分区） | 4 个分区 / **193544 单元**（= 24193×8）/ 80721 节点，dev 0.0 ✅ | 1.6 s |

## 三个坑（都是这次踩出来的）

1. **gmsh 的 .inp 不能直接喂**。gmsh 每体积写一个 `*ELEMENT` 段（整机 59 个 C3D4 段 + 一堆 T3D2/CPS3 边界段）；PanaPara 的 .inp 读取器只认 HyperMesh 风格：**单条 C3D4 段、段前有一行 `**HW_COMPONENT`**。
   - 多段 → 它只读到一部分四面体（24193 → 只细化出 67552 单元，dev -65%/-82%）；
   - 单段但没有 `**HW_COMPONENT` 行 → 解析器在节点段之后死循环（进程常驻、无产物）。
   - 处理：`gmsh_to_panapara_inp.py`（本目录）把 NODE+C3D4 抽出来、合并成单段、元素 id 重编 1..N、插 `**HW_COMPONENT` 行。
2. **工作目录路径不能含数字**。PanaPara 用正则取子网格文件名里**第一个数字**当子分区号（`_subPartIndex`）。路径里带数字（如 `...crossframe_one2...`）会让 4 个分区全写同一个输出文件（stderr: `conflicted file name`），最后只剩 1/4 的结果。
3. **cae_lanes.panamesh.parse_inp 会把 T3D2/CPS3 也算进单元数**（gmsh 的 .inp 里 24193 个 C3D4 被数成 48276）→ 计划的名义单元数虚高、偏差判定 WARN。规范化后的输入（只剩 C3D4）就没这个问题。

## 复现命令

```bash
# 1) gmsh（pip install gmsh）读 STEP 出粗网格 → 见 gmsh_mesh 脚本
# 2) 规范化成 PanaPara 能吃的单段 .inp
python gmsh_to_panapara_inp.py coarse.inp tetmesh.inp
# 3) 放到一个不含数字的目录，再用 cae_lanes.panamesh.run_refine(...)
```
