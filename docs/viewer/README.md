# cae-lanes Results · 使用说明

[English](README.en.md) · [数值复核](verification.md) · [在线体验](https://amano-tooko.github.io/cae-lanes/?case=beam&lang=zh)

[Release Notes](release.md) · [宣传素材](media/)

## 九个本机响应工况

[在线查看工况导航](https://amano-tooko.github.io/cae-lanes/?guide=responses&lang=zh) · [九工况安装、求解与回放](responses.md)。下文介绍开源静力查看器。响应查看器使用单独的 `cae-lanes-response` 入口，仅读取自己生成并通过复核的标准算例。

## 安装 0.7.0

演示数据随 wheel 安装，任意工作目录均可启动。打开终端输出的回环网址。默认端口为 8765。

```powershell
python -m pip install cae-lanes==0.7.0
cae-lanes-viewer
```

点击首页两个算例按钮直接进入标准工况，选择自动演示可按步骤查看固定位置数值。任意手动交互都可退出讲解。在 GitHub Pages 上，模型就绪后会匿名请求 GitHub 公开仓库的 Star 数，缓存六小时。失败时隐藏数量。本地服务和离线文件不自动访问 GitHub。右上角 Star 打开仓库，由用户自行决定是否点星。反馈菜单提供问题和建议模板，只在标题中填入公开算例名或“本地查看器”。提交前请自行检查内容。

支持提示仅在体验后出现一次，点击 × 永久关闭，状态保存在当前站点的 localStorage 中。清除站点数据或更换端口会重置状态。录屏前可在反馈菜单开启录屏模式，或使用 `?record=1`（已有参数时加 `&record=1`）。纯模型展示和全屏也会隐藏提示。

## 两种打开方式

- **离线回放**。用支持 WebGL 2 和 DecompressionStream 的现代浏览器打开完整 viewer_demo 目录里的 index.html。压缩包需先解压。全部脚本、字体回退和数据在本机，不访问 CDN。不要单独复制 HTML。页面不会提交求解。
- **本机求解**。从源码根目录启动下方命令，打开 [127.0.0.1:8765](http://127.0.0.1:8765)。只回放无需安装 Python 扩展。重新求解需要单独安装 ccx，板还需要项目已有的 plate 扩展。Windows 可沿用 WSL Ubuntu，或将 CAE_CCX_EXE 指向本机可执行文件。

```powershell
python -m cae_lanes.viewer
# 需要开孔板建模时，在项目虚拟环境内安装
python -m pip install "cae-lanes[plate]==0.7.0"
# 若已有 Quest 源码、tests/lib.mjs、Node.js 和对应 npm 依赖，可改用
python -m cae_lanes.viewer --quest "Quest源码目录"
```

可用 --port 修改端口，--demo 指定可信静态目录，--jobs 指定本地工作目录。安装本地源码后也可运行 cae-lanes-viewer。wheel 内含数据，源码启动默认读取仓库根目录的 viewer_demo。原 CLI 和 MCP 不导入图形模块。Ctrl+C 停止服务，先取消活动任务。只在可信本机运行，勿反向代理或向公网开放。

## 建议验收顺序

1. 默认 1 N 梁，先看未变形线框和变形云图。左键旋转，滚轮绕指针缩放，右键或 Shift 拖动平移。双击适配。ISO、XY、XZ、YZ 可切换视角。纯模型用 Esc 返回。播放键只改变静力位移显示倍率。色标与探针始终使用未放大的场值。
2. 点击实体可见面选最近的真实面节点及所属单元。也可输入原始编号。内部实体单元可查连接表，内部节点可按编号读取。数值按 mm、N、MPa 表达。色标框可手动裁剪，自动恢复本级范围。极值按真实网格节点统计，不计插值细分点。
3. 拖动底部网格级别，或单击曲线和左侧收敛分析表。观察梁的第二级和第三级。响应图含参考线，相邻变化图含双步阈值，参考偏差图含工程容差。线性或对数切换针对横轴。顶栏验收指完整序列，右侧收敛指当前级。100 N 只有同一 640 单元网格的两种工况，不判网格收敛。
4. 切换至开孔板，打开网格，比较 6 到 384 段。关闭网格后选完整对称重建和孔边。拾取单元可打开原始九个积分点、加权平均及未平均角点外推表。完整视图保留源编号，重建分区共用编号。反力、统计、CSV 与 JSON 均指源模型。左下角为同级宽板对照，窄屏可滚动。
5. 通过导出菜单保存当前云图、透明图、线框图、白底收敛图、节点 CSV、当前网格及全序列摘要 JSON 或 HTML 验收表。用浅色主题、关闭标记或边界可获得较干净的图片。原始积分点留在本机 DAT 和独立数据包中。
6. 本机版选择参数化求解，修改尺寸、材料、载荷和网格级数。编辑窗口只显示二维尺寸预览。梁从 10×1×1 开始，3–5 级。板从 6 段开始，3–7 级。要求 2 ≤ L/W ≤ 10、0.05 ≤ d/W ≤ 0.5。输入正的载荷大小，梁沿 −Z，板沿 +X。100 N 非线性是预计算对照，新研究均为线性。完成后新结果加入本次会话，验收失败仍可查看。取消或失败后返回原工况。
7. 正式接入请按下节指定服务和专用工作区。测试用 --quest 模式按建模、网格、求解、读取、复核、收敛、报告依次执行。每次在独立测试实例提交，不替换现有工作区计划。默认任务目录 ~/.cae-lanes/jobs/随机编号 下保留 input.json、raw、worker.log、结果与阶段标记。沙箱另存 quest.json 和 ledger.json，HTTP 方式写入各阶段 .request 和 receipts.jsonl。一次只运行一个研究。刷新网页不会恢复任务列表。独立及沙箱模式取消以终止本机进程树实现，跨 WSL 边界的退出需检查相关日志，取消的残留文件不算结果。

## 已运行的 Quest 服务

使用服务现有的正式令牌，在启动进程的环境中设置 QUEST_TOKEN，不要写入网页、命令行参数或仓库。以下命令只连接本机回环端口。请使用已存在的独立、可信工作区，替换示例目录和端口。

```powershell
cae-lanes-viewer --quest-port 3110 --quest-ws "<独立工作区的绝对路径>"
```

仅当提交表单勾选 Quest 才访问服务。正式模式无需 Quest 源码、Node SDK 或测试辅助目录。HTTP 客户端通过 x-quest-token 鉴权，要求 nodeWait、requestId 及 guardedCancel。每项研究新建独立子目录，每一阶段只派发一次 Quick，不替换计划。查询只读单节点接口，取消绑定 nodeId 和 jobId。审批或网络异常时停止派发，检查本机任务目录的回执和 Quest 控制台，勿另起相同任务。没有自动恢复或自动审批。Windows 解释器路径须无空格及 shell 特殊字符。服务与查看器需共享本机文件和解释器访问权限。

## 失败结果

原始数据可复核但数值未通过时，收敛节点失败，正式报告被阻断。diagnostic.json 和可视化数据仍可读取。导出的 HTML 明示禁止交付。若输入或原始结果不完整，保留现场与错误信息，不生成可交付报告或不可信云图。顶栏汇总为全序列判定，当前网格的变化率独立显示。100 N 对照只做同网格静力复核。

## 构建和测试

```powershell
# 完整重算，原始目录须为新目录
python -m tools.viewer_build build/new-study build/new-demo
# 使用已有原始目录重新核验并生成静态包
python -m cae_lanes.viewer.pack build/view viewer_demo
python -m unittest discover -s tests
# 浏览器测试需 Playwright Python 与本地 Chrome、Edge
python tools/viewer_browser.py chrome msedge software
```

仅将经过核查的 viewer_demo 内容用于未来静态托管。不要包含原始任务目录。项目许可见 [LICENSE](../../LICENSE)，求解器和建模工具另见 [DEPENDENCIES](../../DEPENDENCIES.md)。

## 范围

基础静力页读取本项目规定的单步 CalculiX C3D8I 与 CPS6 研究。没有通用 FRD、ODB、VTK 导入、任意单元库、体切片、真实瞬态或材料屈服判定。未输出的梁应力不可选。板为无厚度挤出的平面应力中面。极大显示倍率可能导致图形翻转或裁剪。桌面鼠标为主要输入，手机支持布局与单指拖动，未实现双指手势。离线版需保留全部同级脚本，浏览器禁用本地脚本或 WebGL 时请调整浏览器环境。
