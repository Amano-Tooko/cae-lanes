## Interactive 3D Viewer and Verified Simulation Workflows

[Live demo](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=en) · [Plate stress](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=en) · [Install](https://pypi.org/project/cae-lanes/0.6.0/) · [Examples](https://github.com/Amano-Tooko/cae-lanes/tree/v0.6.0/examples) · [Guide](https://github.com/Amano-Tooko/cae-lanes/blob/v0.6.0/docs/viewer/README.en.md) · [Changelog](https://github.com/Amano-Tooko/cae-lanes/blob/v0.6.0/CHANGELOG.md)

Rotate the cantilever, inspect displacement on five solid meshes and probe plate stresses at nodes or integration points across seven refinement levels. The browser replays precomputed CalculiX results without an account or solver. Static deformation is magnified for display.

Install the bundled offline viewer with `python -m pip install cae-lanes==0.6.0`, then run `cae-lanes-viewer`. New studies use local CalculiX and the plate extra where applicable. Optional Quest HTTP execution records each stage. Failed numerical checks block delivery and keep independently verified fields available for diagnosis.

## 交互式三维查看器与仿真验收工作流

[在线体验](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh) · [孔边应力](https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh) · [安装](https://pypi.org/project/cae-lanes/0.6.0/) · [算例](https://github.com/Amano-Tooko/cae-lanes/tree/v0.6.0/examples) · [使用说明](https://github.com/Amano-Tooko/cae-lanes/blob/v0.6.0/docs/viewer/README.md) · [完整变更](https://github.com/Amano-Tooko/cae-lanes/blob/v0.6.0/CHANGELOG.md)

浏览器可直接回放真实 CalculiX 结果。旋转悬臂梁，比较五级实体网格的位移与收敛，或在七级开孔板网格中查询节点和积分点应力。动画按倍率放大静力变形。

运行 `python -m pip install cae-lanes==0.6.0` 后执行 `cae-lanes-viewer` 即可离线查看。新工况使用本机 CalculiX，开孔板还需 plate 扩展。可选 Quest HTTP 后台执行。数值验收失败会阻断正式报告，复核一致的场数据仍可用于诊断。
