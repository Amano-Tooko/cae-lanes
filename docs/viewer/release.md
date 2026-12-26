## cae-lanes 0.7.0 · Local response studies / 本机响应分析

[Live CalculiX demo](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en) · [九工况导航](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=zh) · [Setup](https://github.com/Amano-Tooko/cae-lanes/blob/v0.7.0/docs/viewer/responses.en.md) · [中文说明](https://github.com/Amano-Tooko/cae-lanes/blob/v0.7.0/docs/viewer/responses.md)

Explore the beam and plate immediately in your browser. The new study guide covers nine additional local benchmarks. Switch buckling and vibration modes, compare direct and modal responses, scrub explicit contact frames, and link transmission loss to acoustic sections. The base install retains 29 MCP tools.

浏览器可直接操作开源悬臂梁和开孔板。新增九个本机响应工况，涵盖屈曲、固有振型、频响、瞬态、显式振动、接触碰撞、直管、二维支管和三维声学黑洞。可联动查询曲线、模型和剖面。保留 29 个 MCP 工具。

**Static replay / 静力回放**

```sh
python -m pip install cae-lanes==0.7.0
cae-lanes-viewer
```

**Local benchmark results / 本机响应结果**

```sh
python -m pip install "cae-lanes[responses]==0.7.0"
cae-lanes-response --help
```

Generate the matching results with your own licensed software. No commercial results or licenses are included. Acoustic peaks are sampled. Their frequencies and heights have not strictly converged.

请使用本机已授权的对应软件生成算例结果。公开版本不含商业求解结果或许可证。声学峰值来自离散扫频，峰位与峰高尚未严格收敛。
