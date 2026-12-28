# CAE 工程台 Beta

[上手与工作站](../../../docs/pocket/README.md) · [构建、签名与模拟器](../../../docs/pocket/BUILD.md) · [摘要与验证范围](../../../docs/pocket/RELEASE.md)

`org.caelanes.pocket.beta` 是独立包。旧实验包可以保留，草稿互不共享。应用内置计算和渲染资源。INTERNET 权限用于用户主动配对的回环服务和独立模拟器的宿主别名。离线试算无需连电脑。

`Studio.java` 提供本地资产、经系统选取的文件、固定格式存储、导出与配对接口。`assemble.py` 使用调用者提供的密钥，经签名与对齐检查后写出 `build/abc/android/CAE-Pocket-beta.apk` 及其 SHA-256 文件。发布资产不包含签名密钥、工作站或第三方商业求解器。
