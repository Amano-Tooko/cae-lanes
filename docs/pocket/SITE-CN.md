# CAE Pocket 独立站与项目站

[中文上手](README.md) · [English](README.en.md) · [已核实功能与配图](ZHIHU.md) · [构建依赖](BUILD.md)

独立站为 `caepocket.cn`。常规版本更新仅替换静态内容，保留已有域名和托管设置。构建和测试都不会写入托管服务、账号或 DNS。域名注册或实名认证、GitHub 域名所有权验证、站点绑定和 HTTPS 证书签发是四件事。公开宣传前须分别核对。

## v0.8.1 更新顺序

1. 先保留两个站的完整上一版和 v0.8.0 资产。等 GitHub Release 中的 [APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.1/CAE-Pocket-beta.apk) 和 [摘要](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.1/CAE-Pocket-beta.apk.sha256) 可公开下载后，再按 [RELEASE.md](RELEASE.md) 核对文件、签名和正文。此前保留旧下载按钮和旧协议提示。
2. 独立站同批替换构建清单内的 31 个文件，保留仓库原有 CNAME 等部署配置。不要给 `pocket/studio.bin` 的原始 gzip 数据额外标注 `Content-Encoding: gzip`，避免客户端拿到已解压的 HTML。复测下载、语言切换和断网试算。
3. 项目站仅从主仓库 main 手动运行 Pages 工作流，沿用现有隐私选择。默认构建关闭统计。此站只使用项目站的 28 个文件，不能用独立站 ZIP 覆盖。核对原查看器、`/cae-lanes/pocket/?lang=en` 和 `/cae-lanes/pocket/#replay`。两个域名各自保留本地工程。

## 本地构建检查

本轮独立站产物由 31 个文件组成。根页只含说明、首档双孔回放和工作台加载器。新增的 `pocket/studio.bin` 是同次构建完整 `pocket/index.html` 的 gzip 数据，须按原始二进制文件提供。浏览器解压后按完整 HTML 长度和 SHA-256 核对，再在原站点打开。无解压支持时取完整 HTML。不可混用不同版本的根页、数据文件和工作台。保留旧站完整归档以便整体回退，不要清理用户浏览器数据或强制刷新。详见[同源升级和冷启动验证](NEXT-01.md)。

## 两个站点的分工

| 地址 | 入口 |
| --- | --- |
| `https://caepocket.cn/` | 直接返回手机首页 HTML。可从浏览器开始二维或小型三维静力试算 |
| `/pocket/`、`/pocket/index.html` | 同域名兼容入口。与根路径共用浏览器存储 |
| `/#replay`、`/pocket/?case=two-hole` | 偏心双孔板四档预计算回放，未收敛，仅诊断 |
| `/#workstation`、`/#my-studies` | 工作站说明、当前站点的工程列表 |
| `/viewer/` | 原 CalculiX 查看器。根路径带 `?case=beam`、`plate`、`linear`、`nonlinear` 或 `?guide=responses` 时也会进入查看器。只转发已知选项 |
| [现有项目站](https://amano-tooko.github.io/cae-lanes/) | 根路径继续是原查看器，保留查询参数、所有算例脚本和 [原试算地址](https://amano-tooko.github.io/cae-lanes/pocket/) |

**独立站与项目站分别维护。** 保留现有仓库的 Pages 设置、手动工作流及其 `build/pages` 产物。独立站点可以是专用的 GitHub Pages 项目仓库或另一个支持 HTTPS 的静态站点。独立目录的入口已经放在根层，无需服务器重写、反向代理、远程 API 或跳转到 GitHub。

直接给原项目仓库绑定域名会将它的项目站根映射到自定义域根，原根仍有查看器，无法同时默认显示手机首页。若同时替换原站内容，历史无查询链接、脚本的相对位置和收藏的深链都可能受影响。不要依赖默认域名重定向保留原始分发路径。给账户级站点绑定还可能影响同一账户下其他项目。参见 [GitHub 的域名作用范围](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages)。

两域名的浏览器工程记录和隐私偏好互相独立。现有用户可回到原地址恢复草稿。请勿声称换域名能迁移工程，也不要在 URL 中传递工程。独立站构建固定关闭第三方统计，没有 Umami ID、统计请求或远程脚本。原项目站的 [可选统计及关闭偏好](METRICS.md) 保持原范围。托管商的 HTTP 日志另行管理。浏览器加载完整页面后，可以断网继续计算。离线再次打开请预先保存完整的手机 HTML，浏览器缓存不保证离线重载。

## 构建、检查与复验

从干净源码根目录按 [BUILD.md](BUILD.md) 的 Web 部分准备资源，执行到 `check_release.py`。不构建 Android。使用新的目标路径，脚本会拒绝覆盖已有站点或 ZIP。下列第一条命令会重新生成一份独立的无统计页面，并检查原查看器资源清单。

```sh
python -B tools/canvas_abc/site_cn.py --archive build/caepocket-cn.zip
python -B tools/canvas_abc/site_cn.py --archive build/caepocket-cn.zip --check
python -B tools/canvas_abc/test_site_cn.py
python -B tools/canvas_abc/test_pages.py
python -B tools/canvas_abc/test_pocket_metrics.py
python -B -m unittest discover -s tests -p test_viewer.py -v
```

`--out` 可换站点目录。`--check` 对照本次构建环境逐字节复核站点和可选压缩包，不接受多余文件、符号链接、注入脚本或混入 APK。环境或编译器变化时请在同一环境重新构建并记录哈希。保留 `build/caepocket-cn.zip` 及其 SHA-256 作为本次验收对象。只交付压缩包内的站点内容，勿上传 `build/` 整体、测试截图、工作站、签名文件或密钥。

测试依赖 Playwright、Chrome 和 Python cryptography。浏览器测试在临时回环 TLS 服务运行，用独立 Chrome 进程映射两个站名并临时信任单个测试证书，无需系统信任或 hosts 改动。旧项目查看器的 GitHub 数量请求使用本地拦截，其他外部请求一律阻止并报错。无公网证书、传播速度、国内网络可达性或真机结论。截图和导出写入 `build/site-qa/`。

在本机检查静态路径可临时运行以下命令，打开 `http://127.0.0.1:18468/`。测试后按 Ctrl+C 结束。直接打开 `build/caepocket/index.html` 也可以尝试计算，文件来源的存储行为因浏览器而异。

```sh
python -m http.server 18468 --bind 127.0.0.1 --directory build/caepocket
```

## 审核通过后的部署顺序

以下步骤仅供日后获授权的发布人执行。当前候选无需修改生产。

1. 记录现有 DNS、托管目标、HTTPS 和上一份可用产物。先用[GitHub 的 TXT 验证流程](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages)确认归属，保留验证记录。若域名已有站点、其他占用或冲突记录，先确认迁移与回退窗口。
2. 准备独立静态仓库。在新仓库的空发布目录解压 `caepocket-cn.zip`，以 `index.html`、`pocket/`、`viewer/`、`.nojekyll` 同层作为发布根。分支发布选择该分支及 `/(root)`。先在该项目的临时 Pages 子路径验收，不覆盖原仓库。使用 GitHub Actions 发布时只上传同一静态目录。禁止用 SPA 回退规则把缺失的 JS 返回为 HTML。
3. 在**独立站点仓库**的 Settings → Pages → Custom domain 设置 `caepocket.cn`。分支发布可能由 GitHub 自动写入 CNAME，后续更新须保留该记录。自定义 Actions 发布忽略 CNAME，直接放文件不能替代设置。原仓库不新增 CNAME。
4. 按[GitHub 官方 apex 指引](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)当日数值配置根域。当前 A 记录为 `185.199.108.153`、`185.199.109.153`、`185.199.110.153`、`185.199.111.153`。不用通配符。已有 AAAA 要同时核实。若启用 www，可将 www 的 CNAME 指向站点所有者的 `<owner>.github.io`，不含协议或路径。其他托管服务应遵循其自己的 DNS 要求。
5. 等待 DNS 检查、证书签发和 [Enforce HTTPS](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https) 可用。用公开网络重新验证双域名、原始深链、证书链和资源响应，再将新域名写入公开推广链接。不可跳过证书校验。

```sh
curl -fsSIL https://caepocket.cn/
curl -fsSIL https://caepocket.cn/pocket/
curl -fsSIL https://caepocket.cn/viewer/plate6.js
curl -fsSIL "https://amano-tooko.github.io/cae-lanes/?case=plate&lang=zh"
curl -fsSIL https://amano-tooko.github.io/cae-lanes/pocket/
```

## 放行与回滚

- 在新域根地址确认首屏、APK 版本提示和未收敛警告。用手机浏览器断网修改开孔板载荷并求解，再恢复网络，试下方两组回放和旧网址的用户存档。到 [v0.8.1 发布页](https://github.com/Amano-Tooko/cae-lanes/releases/tag/v0.8.1) 核对下载和摘要。新版扫码或短码配对使用同版 Android 和工作站。
- 任一关键路径、证书、隐私或数字校验失败，停止宣传，保留失败日志。优先在独立站原绑定下恢复上一份已验收静态文件，复核文件清单及响应。首次部署没有可用前版时，恢复变更前 DNS，等待旧指向消退并确认无记录指向待停用站点，再移除该站点绑定。保留域名所有权验证，避免悬空 DNS。不要以清空浏览器存储作为修复步骤。原项目站无需随独立站回滚。
