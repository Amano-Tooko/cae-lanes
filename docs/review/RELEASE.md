## cae-lanes 0.5.0 · Open FEA workflows

Run a solid cantilever and a plate with a central hole using CalculiX. Generate the model, refine the mesh, inspect the field and check the original solver tables. The examples include an optional Quest workflow and reproducible animations.

- The 1 N cantilever reaches 0.1524% relative error against beam theory. The default 100 N case remains available for linear regression.
- The seven-level plate study reaches gross Kt = 3.1594. Gmsh 4 and 5 are supported.
- Commercial comparisons use your own authorized local results. Set CAE_NASTRAN_REFERENCE to a matching SOL 101 summary if needed. The Abaqus postprocessor defaults to the current interpreter.

Install ccx separately, then run `python -m pip install "cae-lanes[plate]==0.5.0"`. Review [external licenses](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/DEPENDENCIES.md) before redistribution.

## 中文

新增 CalculiX 悬臂梁和中心开孔板两条开源流程，包含参数化建模、孔边局部加密、收敛分析、结果复核和可复现动画。无需商业软件即可运行。支持 MCP 和可选的 Quest 工作流。商业求解器对照改用用户本地授权数据。

[中文快速开始](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/README.zh.md) · [English](https://github.com/Amano-Tooko/cae-lanes/blob/v0.5.0/README.md)
