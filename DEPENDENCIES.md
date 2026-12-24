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
