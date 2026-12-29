# Pocket 网页访问统计（可选）

默认构建不含统计代码。APK、本地 HTML、计算内核和原有三维回放页不接入统计。提供公开 Website ID 后，只有顶层的 https://amano-tooko.github.io/cae-lanes/pocket/ 和同目录 index.html 才会启用。没有远程脚本，没有服务端密钥。普通 Pages 工作流仍生成默认版本。

## 本地复测

按 [BUILD.md](BUILD.md) 准备前端资源和两个 WASM 文件，使用已安装 Playwright 和 Chrome 的环境。以下回归只在临时目录、隔离浏览器和本地请求拦截器中工作。带统计的测试页使用虚构 UUID，不要部署。

```sh
python -B tools/canvas_abc/test_pocket_metrics.py
python -B tools/canvas_abc/test_pages.py
```

可用 `--previous <旧版HTML文件>` 给第一条命令传入本机留存的上一版公开试用页，验证已打开页面、原存档和求解历史。测试不下载旧页面。截图输出到 `build/pocket-check/`。

## 统计口径

| 指标 | 触发时机 |
| --- | --- |
| 浏览量 | 可见网页加载后延迟 1.5 秒，首次操作更早时提前记录。单次打开至多一次，浏览器刷新重新计数。 |
| 访客估计 | 由 Umami 估算，可能受网络、浏览器和隐私设置影响，不能作为准确人数。 |
| plate_start / plate_complete | 中心开孔板模板，发起计算 / 四级计算完毕 |
| free_start / free_complete | 自由二维，发起计算 / 收到最终计算结果 |
| solid_start / solid_complete | 三维本机试算，发起计算 / 三级场通过完整性与物理检查 |
| apk_click / repo_click / feedback_click | 用户点选 Android 下载、GitHub 仓库或反馈入口 |

完成一次计算只计一次。计算完成包含未收敛的诊断结果，不能解读为验收通过。恢复草稿时的自动复算不计入求解。取消、失败或网络丢包都可能导致开始次数大于完成次数。点击次数不证明安装、点星或提交了 Issue。

来源先读明确标注的 `utm_source`，再看浏览器提供的来源域名。仅保留 douyin、xiaohongshu、bilibili、github 四个分类。没有可靠来源就不传来源参数，归为直接或未知。原二维码和历史链接继续可用，不能事后推断来自哪条视频。以后如平台允许使用链接，可用 `https://amano-tooko.github.io/cae-lanes/pocket/?utm_source=bilibili` 标注渠道。不要在链接内填写用户信息。

## 隐私和故障处理

- 启用的构建默认显示可关闭的访问统计说明。关闭后中断本页尚在进行的请求，并在浏览器中记住关闭偏好。已发送的数据不会因此删除。浏览器启用 DNT 或 GPC、无法读取本地存储、嵌入页面及本地文件均不发送。计算和存档功能不依赖统计服务。
- 浏览器仅向固定的 Umami Cloud 收集路径发送页面标识、规范化路径、公开站点 UUID、可选的来源分类和固定事件名。不附带原始来源链接、自由输入、工程、文件、参数、结果、账号、访客 ID 或 Cookie。与任何外部 HTTPS 请求一样，收集端会处理网络 IP 和浏览器请求头。参见 [Umami 指标说明](https://docs.umami.is/docs/metric-definitions)。
- 不等待服务器响应，不接受跳转，不重试，不缓存离线事件。请求最多并发 6 个，2.5 秒超时。拦截、限流、快速离开和网络不通均可能少计。首次来源缺失或共享链接被转发也会影响归因。

## 上线与回退

1. 在自己管理的 Umami Cloud 中登记 amano-tooko.github.io，只用公开的 Website ID。此实现使用 [Umami 官方接收接口](https://docs.umami.is/docs/api/sending-stats)，不支持用 URL 参数指定接收端。启用前确认隐私说明与站点实际使用范围。
2. 创建一个新的空输出路径。以下命令假设已有默认的 `build/pages`。在 PowerShell 中先将公开 UUID 赋给变量 `$siteId`，不用提供账号密码或 API 密钥。

```powershell
python -B tools/canvas_abc/pages.py --out build/pages-counted --umami-id $siteId
python -B tools/canvas_abc/check_release.py --site build/pages-counted --metrics-base build/pages --umami-id $siteId
python -B tools/canvas_abc/test_pages.py --site build/pages-counted
```

3. 在 GitHub Actions 手动运行 `Publish verified viewer`，选择 `main`，在 `pocket_website_id` 输入公开的 Website ID。工作流先校验离线版，再逐字节核对统计版，仅部署通过检查的站点。保持域名和路径不变。上线后在 Umami 后台核对一次真实访问。历史流量无法补录。
4. 回退时重新运行该工作流，留空 `pocket_website_id`。用户不用删除数据或重新安装。已打开的页面会沿用原版本，下一次加载后才切换。
