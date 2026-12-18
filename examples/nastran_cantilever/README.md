# MSC Nastran 静力示例：实体悬臂梁（SOL 101）→ f06 / op2 / h5 → 变形 GIF

本机 **MSC Nastran 2020 SP1**（`D:\MSC.Software\MSC_Nastran\2020sp1\bin\nastran.exe`）实测。

- 模型：1000 × 10 × 10 mm 实心悬臂梁，40 × 4 × 4 = **640 CHEXA**，**1025 节点**
- 材料：E = 210 GPa，ν = 0.3（mm / N / MPa 单位制）
- 边界：x = 0 端面固支（SPC 123456）；载荷：自由端 25 个节点各 4 N，沿 −Z 共 **100 N**
- 解析对照（Euler–Bernoulli）：δ = PL³/(3EI) = **190.476 mm**；名义弯曲应力 Mc/I = **600 MPa**

![deformed](beam_deform.gif)

## 实测读数（`result_summary.json`，由 `make_evidence.py` 从真实结果机器生成）

| 项 | 数值 |
|---|---|
| f06 判定 | `verdict=ok`，`version=2020SP1-CL749017`，`END OF JOB`，FATAL 0，warnings 0 |
| `.log` 末状态 | `NSEXIT: EXIT(0)`，`Real: 1.073 s` |
| OP2 最大位移 | **189.443 mm** @ 节点 1011（T3 = −189.438 mm，T1 = 1.423 mm） |
| 对解析解 | **−0.545%**（3D 实体含剪切/Poisson 效应，略刚于 Euler–Bernoulli） |
| OP2 峰值 von Mises | **642.45 MPa** @ 单元 1 节点 26（固支端角点；较名义 600 MPa 高 7.1%） |
| HDF5 | `beam.h5` 719 KB；`DOMAINS` 只有域 ID=1（静态单域） |
| GIF | `beam_deform.gif` 821,520 B，**12 帧**，1025 节点 / 7680 边（880×715） |
| 耗时 | CLI 求解整段 7.47 s（其中 Nastran 内核 `Real` 1.07 s，其余为启动/估算）；GIF 5.08 s |

## 文件

- `beam.bdf`：输入卡（由 `make_beam.py` 生成；自由字段格式，gif_tool 的 BDF 解析器可读）
- `make_beam.py`：生成 `beam.bdf` 的脚本（参数都在文件头）
- `f06_excerpt.txt`：从真实 `beam.f06`（23059 行 / 2.45 MB）切出的机器生成节选：版本头、节点 1011 位移表、首个 HEXA 应力块（含节点 26 的 von Mises 6.424504E+02，与 OP2 读数一致）、末尾 `END OF JOB`
- `result_summary.json`：全部读数 + 解析对照 + 运行目录产物大小
- `make_evidence.py`：从一次真实运行目录生成上面两个证据文件
- `beam_deform.gif`：nastran-gif-tool 输出

## 复现

```bash
# 1) 重新生成输入卡（可选；仓库里的 beam.bdf 已是同一脚本产物）
python examples/nastran_cantilever/make_beam.py

# 2) 求解 + 判 f06 + 读 OP2（末行打印 NASTRAN-RUN-OK；不靠退出码）
python -m cae_lanes.nastran run --bdf examples/nastran_cantilever/beam.bdf --workdir out/beam

# 3) HDF5 → 变形 GIF（静态单域自动合成 12 帧 ramp）
python -m cae_lanes.nastran gif --bdf examples/nastran_cantilever/beam.bdf --h5 out/beam/beam.h5 --out out/beam/beam_deform.gif --frames 12 --duration 300

# 4) 重新生成证据文件（可选）
python examples/nastran_cantilever/make_evidence.py --run-dir out/beam
```

MCP 等价工具：`nastran_cmd`（只造命令）→ 队列执行 → `nastran_check`（判 f06）→ `nastran_op2`（读位移/应力）→ `nastran_gif`。

## 这张卡里踩过的坑（都已写成护栏）

1. **OP2 靠 `PARAM,POST,-2`**（当前格式，OMACHPR=NO）；**HDF5 在 2020 版靠 `MDLPRM,HDF5,2`**——只写 `PARAM,POST,-2` 有 `.op2` 没有 `.h5`（2022.2+ 才推荐 `HDF5OUT`）。
2. **`END OF JOB` 不等于成功**：模态试算缺 RHO 时 f06 出现 `*** USER FATAL MESSAGE 4683 (LANSIP)` / `MASS MATRIX NEEDED FOR EIGENVALUE ANALYSIS`，末尾照样有 `* * * END OF JOB * * *`。所以 `judge_f06` 先判 FATAL，再认 END OF JOB。
3. **nastran-gif-tool 只读 `NASTRAN/RESULT/NODAL/DISPLACEMENT` 且只取 `DOMAIN_ID>=2`**；SOL 101 静态 HDF5 只有域 ID=1 → 直接喂给它 `frames: 0`，报 `ValueError: need at least one array to concatenate`。本 lane 的 `nastran_gif`/`run_gif` 会复制 h5 并合成 N 帧 ramp（域 ID=2..N+1，位移 × k/(N-1)，t=帧号，非物理时间；原 h5 不动），再调 gif_tool。
4. **SOL 103 模态的 HDF5 存的是 `EIGENVECTOR` 而不是 `DISPLACEMENT`**（且 MAT1 必须带 RHO）；gif_tool 不认，本 lane 明确报错不瞎画。
5. `nastran.exe` 的 `batch=yes` 在 2020 Windows 上会报 USER WARNING "not available on this platform"（无害）；本 lane 不传它。Nastran 还在 cwd 留下一个 Windows 保留名 `nul` 文件，清理运行目录时别用 `shutil.rmtree` 直接删。
6. pyNastran 读 OP2 会把 INFO/WARNING 打到 stdout，导入时还调 `git describe` 往 stderr 喷 fatal；`read_op2()` 已重定向（否则 MCP stdio 的 JSON-RPC 流会被污染），导入时也临时压掉 fd 2。
