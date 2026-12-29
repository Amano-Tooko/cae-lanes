# CAE Pocket · CAE-POCKET-NEXT-01

下文记录 NEXT-01 首轮本地验收的原始版本与测量值。v0.8.1 的安装包、覆盖升级复测和新版配对请看[发布说明](RELEASE.md)。

首轮本地验收范围如下。独立站首页、网页工程台与 Android 的显示层更新，未部署。旧版 APK 保持不变。求解内核、网格算法、复核方法和阈值沿用原版。

## 使用与范围

- 首页三个并列入口依次为「立即开始建模」「体验仿真算例」「下载 Android」。第一项和「＋ 新工程」共用空白二维建模入口。第二项另建可编辑的中心开孔板，第三项指向公开的 v0.8.0 Beta。该 APK 只能使用匹配版本的工作站，不支持开发版新配对协议。
- 「我的工程」位于下方。独立站根页滚到此处才读取二维名称摘要，支持数据库枚举的浏览器还能看到三维数量。打开列表后可管理历史工程、导出本机备份。页面和 APK 各自保存工程。项目站、独立站、不同浏览器和本地文件不共用存档。
- 中英文切换优先级为显式 `?lang=en` 或 `?lang=zh`、已保存选择、系统语言。中文环境默认中文，其余默认英文。显示层仅更新文案，切换不会重置输入、变更工程名、重算或改写结果。存储受限时偏好可能只在当前页有效。中文本地指令、用户文本、外部求解器原始信息、历史项目名称及独立的旧草绘工具可能保留原文。
- 网页二维和受限三维使用本机 WASM。双孔板首屏显示第一级预计算单元结果，选择后可进入完整四级回放。未收敛只供诊断。网页不提交工作站任务。Android 测试版的工作站接入需匹配的自有电脑和私有隧道。
- 在独立站根页「我的工程」选择「下载离线版」，保存完整 HTML。离线用浏览器打开此文件可计算。直接打开站点目录的 `index.html` 也可从入口进入相邻的完整页面，移动交付时不要只拷走根页。

## 加载和升级

根页按操作取同源 `pocket/studio.bin`。它是完整离线 HTML 的固定 gzip 副本，按二进制静态文件提供，不要再标记为 gzip 内容编码。支持流解压的浏览器显示下载进度，其他现代浏览器取 `pocket/index.html`。两条路径都以完整 HTML 的字节数和 SHA-256 校验，再打开对应入口。30 秒未收到新数据会中断。下载失败由用户点重试，版本不一致也可手动刷新首页。无第三方脚本、后台自动刷新、定时重试或新统计。完整 HTML 可直接访问。旧回放和原项目站入口见[站点说明](SITE-CN.md)。

不迁移或删除 `cae.domain.v1`、`cae/plate/v1/offline` 和 `cae-solids-v1/models`。旧格式或损坏的二维存档触发写保护。检测到另一窗口写入时停止对应存档写入。三维在同一事务内复查记录时间，跳过无法识别的模型并提示。版本检查与备份属于数据保护，不能证明存档内每个字段都正确，也不能消除旧客户端同时写入的所有竞态。

首次读取的已有记录在独立 IndexedDB 的 `cae-pocket-backup-082/first` 保留首份快照。存储被禁用、配额不足或浏览器清理站点数据时不能保证持久性。「导出本机备份」包含可读的原记录、当前记录和待保存的二维修改，读取失败项见 `unavailable`。Android 原生导出上限 1600 万字符。该文件可能含工程、图片及任务摘要，应私下保存，本轮没有跨设备一键恢复。升级前先导出重要项目。回退请同时恢复旧版站点的完整文件集合，不清空站点数据，不强刷正在工作的标签页。

## 复验

先按 [BUILD.md](BUILD.md) 安装依赖和准备本机资源。以下操作使用不存在的输出目录。旧版参数指向已验收基线 `7cf15a1` 的独立站目录，须同时有根页和 `pocket/index.html`。Chrome 测试仅在隔离环境中将测试域映射到临时回环 HTTPS，旧版项目为测试期间创建的合成数据。

```sh
python -B tools/canvas_abc/pages.py --out build/pocket-next-01-project
python -B tools/canvas_abc/site_cn.py --out build/pocket-next-01 --archive build/pocket-next-01.zip
python -B tools/canvas_abc/site_cn.py --out build/pocket-next-01 --archive build/pocket-next-01.zip --check
python -B tools/canvas_abc/test_site_cn.py --site build/pocket-next-01 --project build/pocket-next-01-project
python -B tools/canvas_abc/test_next.py --site build/pocket-next-01 --previous PATH_TO_PREVIOUS_SITE
python -B tools/canvas_abc/test_pages.py --site build/pocket-next-01-project
python -B tools/canvas_abc/test_dual.py --site build/pocket-next-01-project
python -B tools/canvas_abc/test_pocket_metrics.py
python -B -m unittest discover -s tests -p test_viewer.py -v
```

Android 构建需已准备好 SDK 34、JDK 17、构建工具与 ZXing。下列命令只构建隔离的 `org.caelanes.pocket.nextqa`，生成一次性测试证书，不读写发行密钥。仅限配置好 Windows 专用 CAE34 AVD 的环境运行第二条。独立 ADB 服务使用 15073 端口，只访问 emulator-5588，启动只读覆盖层并在测试后关闭。测试 APK 不用于分发或覆盖安装。

```sh
python -B tools/canvas_abc/android/test_apk.py
python -B tools/canvas_abc/android/preview.py PATH_TO_ISOLATED_ANDROID_LAB --locale-test
```

## 本轮结果

Chrome 159，360 × 800、393 × 873、844 × 390、1440 × 900，另测英文横屏和离线文件。对照在同一台机器上用 CDP 设置 40,000 B/s、100 ms 延迟、无缓存。回环 HTTPS 服务未对 HTTP 响应另作压缩。每种构建一次，计时从导航开始，按钮可用指已绑定点击操作。可编辑指自动点击进入后拉应力输入框可用，不含求解时间。

| 场景 | 根 HTML | 进入算例另取 | 下载入口可见 | 仿真按钮可点击 | 开孔板可编辑 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 旧版 | 1,038,227 B | 0 B | 3.043 s | 26.126 s | 26.190 s |
| 候选版 | 50,987 B | 655,580 B | 1.018 s | 1.027 s | 18.103 s |

这是本机受控对照。未测真实 CDN 内容编码、缓存、不同地区网络和不同手机。无流解压时需下载完整 1,128,922 B，弱网下可能慢于旧版。新站增加一个压缩副本，打包体积相应增加。原版整页、首轮未压缩按需版本、最终版的开孔板可编辑时间分别为 26.19 s、30.38 s、18.10 s。

- 断网实算长板端面拉应力 10 / 5 MPa，48 段孔顶 S11 为 31.529 / 15.765 MPa。三维杆三档网格端均位移 0.003 mm，反力 −2,000 N，应变能 3 N·mm。双孔偏心板重开仍为未收敛诊断。
- 同一来源旧版建二维空白、弧边、双孔、开孔板和三维杆，升级后核对名称、原始记录、备份、历史、结果和重算，再回退旧包重开。异常覆盖损坏 JSON、未知版本、禁用存储、跨页冲突、未知三维记录、缓存混版和断网重试。旧页面在换包时继续运行。
- Android 14 CAE34 模拟器实测中文三维杆转英文、英文四级长板转中文、强停重开恢复。模拟器未开飞行模式，离线验证由浏览器断网测试覆盖。工作站只做本机独立回环的二维码、撤销、会话恢复和入口回归。未测真机、公开 APK 原位升级、商软或真实集群。
- 原始记录在 `build/next-qa/cold.json`，截图在 `build/site-qa/`、`build/next-qa/`、`build/locale-avd/`。仅站点 ZIP 属于静态发布候选。

## 后续路线

以下为规划，不计入本次交付。各新增物理场都需明确单位、边界、结果提取位置和收敛门槛，补解析解或独立求解器对照、缺失与损坏结果以及不收敛反例。未通过仅供诊断。

1. 完整工程跨设备导入、恢复与主动分享，三维多面载荷和约束、材料库、梁壳桁架、路径提取、报告。优先复用现有工作站的多面耦合、Gmsh 网格、CalculiX 与结果复核接口。
2. 优先模态。复用 `examples/nastran_dynamics` 的频率、振型及归一化口径，区分特征向量动画与静力变形演示。继续稳态热传导、热应力、线性屈曲、谐响应与瞬态。屈曲可参考 `examples/nastran_buckling`。桌面能力不代表已在手机端实现。
3. 接触摩擦、弹塑性、装配、自适应加密、Slurm 和商用求解器远程适配。复用 `examples/mesh_refine`、桌面任务隔离与回执机制，另行验证权限、许可证和资源上限。
