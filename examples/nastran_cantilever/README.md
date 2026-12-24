# MSC Nastran 静力示例：实体悬臂梁（SOL 101）→ f06 / op2 / h5 → 变形 GIF

需要本地授权的 MSC Nastran。

- 模型：1000 × 10 × 10 mm 实心悬臂梁，40 × 4 × 4 = **640 CHEXA**，**1025 节点**
- 材料：E = 210 GPa，ν = 0.3（mm / N / MPa 单位制）
- 边界：x = 0 端面固支（SPC 123456）；载荷：自由端 25 个节点各 4 N，沿 −Z 共 **100 N**
- 解析对照（Euler–Bernoulli）：δ = PL³/(3EI) = **190.476 mm**；名义弯曲应力 Mc/I = **600 MPa**

## 本地输出

输入卡和脚本保留在本目录。用 make_evidence.py 在授权范围内生成本地参考值。请勿提交求解日志和结果。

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
