# Code and external software · 许可范围

The [MIT license](LICENSE) covers original cae-lanes code. It does not relicense external software or combined distributions. The wheel includes the unmodified Mermaid 11.17.2 browser bundle and [its MIT notice](cae_lanes/assets/mermaid-LICENSE.txt).

| Component | Use | Terms to check |
|---|---|---|
| [CalculiX](https://www.calculix.de/) | Separate ccx process | Ubuntu calculix-ccx 2.21 specifies GPL-2 |
| [Gmsh](https://gmsh.info/CREDITS.txt) | Python API loaded in-process for the optional plate example | Check the installed build. The tested 4.15.2 package declares GPLv2+ with exceptions. The tested 5.0.0 binary includes AGPL components and is covered by AGPLv3+ as a whole. |
| [build123d](https://github.com/gumyr/build123d) | CAD | Apache-2.0 and separate dependency licenses |
| [Matplotlib](https://matplotlib.org/stable/project/license.html), NumPy, Pillow | Visualization | Respective distribution licenses |
| Commercial CAD and FEA tools | Optional local integrations | Separate authorization, including any use or disclosure limitations |

The package does not ship Gmsh or ccx binaries. Review the applicable [AGPL terms](https://www.gnu.org/licenses/agpl-3.0.en.html) and source obligations before distributing an integrated application or deploying a network service. This list describes the benchmark stack and is not a complete transitive license inventory.

原创代码保留 MIT。开孔板通过 Python API 在同一进程内加载 Gmsh。实测 5.0.0 二进制构建整体适用 AGPLv3+。另行安装依赖不能自动排除组合程序的许可义务。分发集成程序或提供网络服务前，请核对实际构建和对应源码义务。商业软件需单独授权，公开测试数据前请核实合同。

## CAE Pocket · Android Beta and browser trial

The mobile assets are built separately from the Python wheel. Both public bundles embed the project MIT license and dependency notices under 范围与开源组件 → 显示开源许可 in the 3D editor.

| Browser component | Distribution |
| --- | --- |
| [Three.js r180](https://github.com/mrdoob/three.js/blob/r180/LICENSE) | MIT, including OrbitControls. The import path is rewritten to reference the bundled module. |
| [Manifold 4.0.0](https://github.com/elalish/manifold/blob/v4.0.0/LICENSE) | Apache-2.0. The npm JS and WebAssembly payloads are compressed for local loading. |

The Android pairing preview compiles [ZXing Core 3.5.3](https://github.com/zxing/zxing/blob/zxing-3.5.3/LICENSE) (Apache-2.0) into the APK for local QR decoding. The license is appended to `assets/LICENSE`. The workstation can use separately installed [python-qrcode](https://github.com/lincolnloop/python-qrcode/blob/main/LICENSE) (BSD) for QR generation. The Python decoder zxing-cpp and Pillow are not shipped. The optional workstation QR window uses a separately installed Pillow (MIT-CMU).

The remote Android preview also compiles unmodified [nv-websocket-client 2.14](https://github.com/TakahikoKawasaki/nv-websocket-client) (Apache-2.0). The build pins the Maven JAR digest and appends an attribution to the same Apache license in `assets/LICENSE`. Android Keystore and JSSE are platform APIs. [cryptography](https://cryptography.io/en/latest/faq/) (Apache-2.0 OR BSD-3-Clause) and [websockets](https://github.com/python-websockets/websockets) (BSD-3-Clause) are optional, separately installed Python dependencies. They are not vendored or required by the CLI, viewer, public website or MCP server. See [the isolated connection guide](docs/pocket/REMOTE.md).

The optional [P2P lab](docs/pocket/P2P.md) uses Android WebView's built-in WebRTC data channel and separately installed workstation packages [aiortc](https://github.com/aiortc/aiortc/blob/main/LICENSE) and [aioice](https://github.com/aiortc/aioice/blob/main/LICENSE) (both BSD-3-Clause). No WebRTC library is embedded in the APK by this change. The [workstation pins](tools/canvas_abc/relay/ice-requirements.txt) are independent of the relay and the Python CLI. The local dependency review, including the FFmpeg libraries used by PyAV, is recorded in the lab guide. Recheck transitive licenses before redistributing any binary environment.

Zig, npm, JDK and Android SDK tools are build inputs. The optional workstation uses separately installed Gmsh, CalculiX, NumPy and SciPy. No corresponding solver binaries are included in the APK or Pages. The optional development-only occt-import-js reader is excluded from both public builds. Review [Open CASCADE licensing](https://dev.opencascade.org/resources/licensing) including the exception, corresponding source and relinking requirements before considering a distribution with it.

公开版内置前端许可文本。STL 可直接导入，STEP 走本地工作站登记。开发用的直接 STEP 读取组件不进入分发包。
