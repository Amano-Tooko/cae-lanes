# 在各 MCP 客户端里接入 cae-lanes

先装好（任选其一）：

```bash
pip install cae-lanes
# 或
pipx install cae-lanes
```

确认 `cae-lanes-mcp` 在 PATH 里（`cae-lanes-doctor` 能看到路径）。

> 下面是最常见的几种写法；各客户端的配置位置和字段以自己的文档为准。

## 通用 JSON（大多数客户端通用）

```json
{
  "mcpServers": {
    "cae-lanes": { "command": "cae-lanes-mcp" }
  }
}
```

## Claude Code

```bash
claude mcp add cae-lanes -- cae-lanes-mcp
```

## Codex CLI

`~/.codex/config.toml`：

```toml
[mcp_servers.cae-lanes]
command = "cae-lanes-mcp"
```

## Cursor

项目里 `.cursor/mcp.json`（或全局 `~/.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "cae-lanes": { "command": "cae-lanes-mcp" }
  }
}
```

## Claude Desktop

`claude_desktop_config.json` 里用上面那份通用 JSON。

## DSH（DeepSeek Harness）

在 DSH 的 MCP 配置里加入同样的 server 条目（`command: cae-lanes-mcp`）。具体字段以 DSH 文档为准。

## WorkBuddy / CodeBuddy / 豆包桌面端

新建自定义连接器 / MCP 服务：传输选 **STDIO**，命令填 `cae-lanes-mcp`，参数和环境变量留空即可。

## 接好之后怎么验

```bash
cae-lanes-doctor   # 看本机哪些软件就位
cae-lanes-cases    # 内置案例空间：哪些案例现在就能跑
```

客户端的工具列表里应该能看到 `cae_cases`、`mesh_refine`、`cad_build`、`comsol_solve_cmd` 等 29 个工具（PyPI 0.7.0）。

从 GitHub v0.8.1 源码根目录运行 `python -m pip install .` 并重新连接客户端，可使用 33 个工具。新增 `nastran_bdf_inspect`、`nastran_bdf_create`、`nastran_bdf_convert` 和 `nastran_model`。最后一项默认只生成模型，显式传入 `execute=true` 会启动本机 MSC Nastran 并占用许可证。
先从 `cae_cases` 问起："现在本机能跑哪些案例？"
