# Contributing to cae-lanes · 参与贡献

[简体中文](#zh) · [First issues](https://github.com/Amano-Tooko/cae-lanes/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3A%22good+first+issue%22) · [Help wanted](https://github.com/Amano-Tooko/cae-lanes/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22)

A useful first contribution is a small case that catches a wrong result. For example, moving a force can leave its magnitude unchanged while changing the bending moment.

## Pick a task

Check [open PRs](https://github.com/Amano-Tooko/cae-lanes/pulls) and the latest issue comments before starting. For a listed task, leave a short note with your approach to avoid duplicating someone’s work. A small fix with a reproducer can go straight to a PR. Discuss changes to public interfaces or new dependencies in an issue first.

## Run a focused check

Fork the repository and create a branch from the latest upstream `main`. Run the following from the repository root.

Use Python 3.9+ in a clean environment. [Plate tests](tests/test_plate.py) and [cantilever tests](tests/test_calculix.py) include checks that run with the standard library alone.

```sh
python -m unittest discover -s tests -p "test_plate.py" -v
python -m unittest discover -s tests -p "test_calculix.py" -v
```

## Send a change

Open one focused PR against [cae-lanes:main](https://github.com/Amano-Tooko/cae-lanes/pulls). Include the issue number, what you observed, what you expected and the exact commands you ran. Mention any skipped checks. English and Chinese are both welcome.

Integration checks can skip when optional tools are absent. See the [plate walkthrough](examples/plate_hole/README.en.md) for a solver run. Give units, coordinate axes, sign conventions, mesh and a reference value with a justified tolerance. State whether you ran a solver or only checked the input. Share a small synthetic geometry or generator. Keep licensed decks, private models and solver binaries out of the PR.

<a id="zh"></a>

## 中文贡献指南

[适合第一次贡献](https://github.com/Amano-Tooko/cae-lanes/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3A%22good+first+issue%22) · [正在征集帮助](https://github.com/Amano-Tooko/cae-lanes/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22) · [中文说明](README.zh.md)

一组能识别错误结果的小算例就很有用。比如同样大小的力，作用点不同，弯矩也可能不同。

### 认领与验证

先看 [已有 PR](https://github.com/Amano-Tooko/cae-lanes/pulls) 和任务下的最新留言。想接手时，在对应 Issue 下说一句准备怎么做，方便大家避免重复。小修复可以带复现步骤直接提 PR。涉及公开接口或新增依赖时，请先开 Issue 讨论。

从上游最新的 `main` 创建自己的分支，在仓库根目录运行上方命令。

使用 Python 3.9 或更高版本。[开孔板](tests/test_plate.py)和[悬臂梁](tests/test_calculix.py)均有只需标准库的测试。缺少可选依赖时，集成测试可能跳过。需要实际求解时，参阅[开孔板复现步骤](examples/plate_hole/README.md)，注明求解器及版本。

### 提交 PR

向 [cae-lanes 的 main 分支](https://github.com/Amano-Tooko/cae-lanes/pulls) 提交一个主题明确的改动。写上关联的 Issue 编号、实际与预期行为、复验命令及未执行的检查。中英文均可。

请交代单位、坐标轴、正负号、网格、参考值和误差限依据，并区分输入检查与实际求解。用合成几何或生成脚本复现，勿上传受限输入文件、私人模型或求解器程序。
