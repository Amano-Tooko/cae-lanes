# CAE Pocket · 点对点连接实验 / Peer-to-peer lab

配对参见[工作站指南](REMOTE.md)。只有自行配置所需服务后才能使用可选中继与点对点协商。

## 侧栏与选路

在「工程 → 工作站连接」点已配对的电脑。侧栏显示最近一次成功交换的路径。自动模式按以下顺序尝试。

1. 先访问原配对中的私网地址。连通时不会为本次请求启动 ICE。
2. 直连失败且已有自管 WSS 时，先经它连接并验证工作站与手机。若工作站启用了 `--ice-stun`，两端用这一条已认证的信道交换 WebRTC 连接参数。点对点成功时，模型、计算任务和场值在两端之间传输。中继仍会看到匹配、加密信令的长度、网络地址和时间。点对点也会让双方看到对端网络地址。设备首次配对本身使用原直连或 WSS 路径，不携带模型。
3. 禁用 ICE、WebView 不支持、无法取得映射或协商超时，改用已配置的端到端加密中继。无可用路径时保留工程。需要跳过点对点和局域网时，先勾选「仅用加密中继」，再点电脑重连。没有配置中继时不能使用该选项。
4. 一次操作使用一个数据通道。已开始写入的求解、配对或撤销请求不会自动重发。无法确认结果时，用原工程「找回原任务」。只有能力和结果查询等只读操作可以自动换路重读。不要在状态不明时新建同一求解。
5. 工作站「解除信任」立即使旧绑定不能再通过新的鉴权。撤销不会停止已经运行的求解。保留原 CAE2 绑定和已存档数据，旧端不协商 ICE。电脑移除 `--ice-stun` 后重新启动即可恢复原有选路。

## 工作站选配

沿用 [REMOTE.md](REMOTE.md) 的依赖、私网网卡和私有中继配置。在**独立的工作站虚拟环境**安装以下可选依赖，不要与浏览器回归环境混装。使用自己受控的 IPv4 STUN 端点。这里没有内置公共 STUN/TURN，隔离回归也不需要外部节点。命令示意中的变量由操作者在获准环境提供。

```powershell
$a = "tools/canvas_abc"
python -m pip install -r "$a/relay/ice-requirements.txt"
python -B "$a/remote_station.py" --lan auto --relay $StationConfig --ice-stun "${OperatorIPv4}:3478"
```

- 只在请求协商时绑定所选网卡的临时 UDP 套接字。工作站不接受手机指定的 STUN 地址。工作站只公布一个由自己配置的 STUN 返回的 IPv4 映射候选，删除私网候选并屏蔽关联地址。正式模式拒绝非公网映射。Android 模拟器测试只接受宿主别名。STUN 接收工作站的地址发现请求，不接收模型或凭据。
- 使用 [ICE](https://www.rfc-editor.org/rfc/rfc8445.html)、[aiortc](https://aiortc.readthedocs.io/en/latest/api.html) 和 [WebRTC DataChannel](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/createDataChannel)。工作站删除手机提案中的候选地址，只接受一个数据媒体段。手机发起连通性检查，工作站从通过 ICE 检查的来包学习手机地址。仅在工作站的映射允许手机的来包时成立。严格的端点过滤、对称 NAT、部分 CGNAT、只允许 TCP 或 IPv6 的网络可能只能走 WSS。暂未实现双向候选打洞、TURN 或公网中继托管。
- 协商和数据通道分别校验工作站证书和手机对新挑战的签名。协商绑定的设备代次必须与数据请求相同。WebView 仅传递协商信息和封装后的 TLS 记录，手机设备密钥仍在 Keystore 内。每次任务按原有授权、工程、版本、输入摘要和结果哈希复核。任何路径都不开放通用代理、命令或求解器端口。
- 工作站最多 4 个并发协商或通道，每方向 TLS 记录总量上限 12 MiB。STUN 收集等待 1.2 秒，工作站协商等待 2.5 秒。手机等待本地提案 1.2 秒、信令读写截止 4.2 秒、开通数据通道 3.2 秒、通道内鉴权 4 秒。协商失败后同一连接 20 秒内跳过新探测。上述时限分别作用于各阶段，不含直连尝试、WSS 建连、已提交求解的执行或人工确认。无保活长通道，每次查询有额外协商开销。网络不稳定时可选「仅用加密中继」。

## Dependencies checked locally

[aiortc 1.18.0](https://github.com/aiortc/aiortc/blob/main/LICENSE) and [aioice 0.15.1](https://github.com/aiortc/aioice/blob/main/LICENSE) use BSD-3-Clause. The adapter scopes candidate gathering to one connection via the private aioice connection handle. Keep both versions pinned and rerun the lab when updating them. The workstation environment also contained PyAV 19.1.0 (BSD-3-Clause, linked FFmpeg libraries reported LGPL-3.0-or-later on this Windows wheel), cffi 2.1.1 (MIT-0), cryptography 51.0.1 (Apache-2.0 OR BSD-3-Clause), dnspython 2.9.2 (ISC), google-crc32c 1.9.1 (Apache-2.0), ifaddr 0.2.0 (MIT), pycparser 3.12 (BSD-3-Clause), pyee 16.1.2 (MIT), pylibsrtp 1.2.0 (BSD-3-Clause), pyOpenSSL 26.5.1 (Apache-2.0) and typing_extensions 4.16.0 (PSF-2.0). The Android change uses platform WebView only. No audio or video track, binary dependency, operator credentials or test data is bundled. Do a separate distribution review before shipping Python or native dependencies.
