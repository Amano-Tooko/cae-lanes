# cae-lanes v0.8.1 · CAE Pocket in English and Chinese / 中英双语工程台

[Try it online](https://caepocket.cn/?lang=en) · [网页试算](https://caepocket.cn/?lang=zh) · [Android Beta](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.1/CAE-Pocket-beta.apk) · [SHA-256](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.1/CAE-Pocket-beta.apk.sha256) · [Guide](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.1/docs/pocket/README.en.md) · [中文教程](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.1/docs/pocket/README.md)

- **Start modeling** opens a blank sketch. **Try a simulation** opens an editable plate. **My projects** keeps your local work separate. Switch languages without changing dimensions, loads or results.
- Save a full offline copy or export a private backup. Projects stay in the app or at their original browser address. Local editing commands still use Chinese rules.
- For larger jobs, pair Android with your **v0.8.1 workstation** over private forwarding. Use a one-time code or QR image if you prefer to skip camera access. The browser computes locally. The two-hole replay remains unconverged and diagnostic.

**已有 v0.8.0 正式 Beta 的用户请先导出重要结果，直接覆盖安装，无需卸载或清除数据。** 工程台支持中英文切换。首页可从空白建模，也可直接修改开孔板并求解。「我的工程」保留本机存档。独立站按需加载，支持下载离线版。换域名或换设备不会自动迁移数据。

**工作站需要配套升级。** 扫码、读取二维码图片或输入一次性码时，请用同版工作站和已有私有转发。网页在本机计算。偏心双孔板为预计算回放，网格未收敛，仅供诊断。原有 [CalculiX 查看器](https://amano-tooko.github.io/cae-lanes/)与 [Pocket 项目站](https://amano-tooko.github.io/cae-lanes/pocket/)保留。

| Android Beta | Value |
| --- | --- |
| Package | `org.caelanes.pocket.beta` · `0.8.1-beta.1` (13) |
| Asset | `CAE-Pocket-beta.apk` · 1,123,352 bytes |
| SHA-256 | `5f1dfeadbf031386e5a84b1c4e00951aced13149081351634bb2df3190e29f0a` |
| Signing certificate SHA-256 | `1a4e3a60d880c74d48483cf45ae7a7f5cbd9078d4dce61230d240f2e0a92184e` |

**Update in place** over the official v0.8.0 Beta after exporting important results. Keep application data. API 26+ and a current WebView are required. For legacy pairing keep the [v0.8.0 app and guide](https://github.com/Amano-Tooko/cae-lanes/releases/tag/v0.8.0) with its original workstation.

**Verification / 验证** · Android 14 emulator, official v0.8.0 → v0.8.1. The saved axial bar recovered 0.003 mm and the refined plate recovered 31.528 MPa at the hole crown. 模拟器飞行模式复测了存档、切换语言、重启和重算。恢复网络后，应用通过一次性码连接隔离工作站，三档 CalculiX 轴拉均得到 0.003 mm，随后解除配对。未测实体手机。数值检查与收敛判据保持不变。 [Build and verify / 构建与验签](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.1/docs/pocket/BUILD.md)

This release covers GitHub source and Android Beta. PyPI and the MCP Registry are unchanged.
