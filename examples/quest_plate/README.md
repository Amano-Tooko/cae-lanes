# Quest · optional sandbox

从仓库根目录执行。准备已安装依赖且包含 `tests/lib.mjs` 的 Quest 源码、Node.js、已安装本项目 plate 扩展的 Python 和 ccx。只在本地测试实例使用。示例通过测试辅助接口启动临时服务，动态端口、独立目录、拉取回执，无需连接现有控制台。

```powershell
node examples/quest_plate/sandbox.mjs "Quest源码目录" (Get-Command python).Source
```

将占位符替换成带引号的绝对目录。脚本生成完整 submitted.md，通过 MCP 提交两份计划。以下为相邻节点示意，目录由脚本生成。

```text
---node: solve---
after: mesh
command: python stage.py solve
cwd: <sandbox>
success: "STAGE_OK_solve"
---node: recheck---
after: solve
command: python stage.py recheck
cwd: <sandbox>
success: "STAGE_OK_recheck"
```

doctor → cad → mesh → solve（24、48、96 受控串行）→ recheck → convergence → report。反例在新目录跳过末级求解，验证最后两个节点没有派发。查看[真实事件摘要](../../docs/review/quest.jsonl)。临时目录保留原始文件，勿公开。独立运行用 `python -m cae_lanes.plate study --out demo_out/solo --initial 24 --levels 3`，再运行 `python -m cae_lanes.plate check --out demo_out/solo`。
