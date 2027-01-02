# CAE Pocket · Android Beta

[Workstation and public frame](WORKSTATION.md) · [Local statics, contact and modes](MECHANICS.md) · [Previous version](https://github.com/Amano-Tooko/cae-lanes/releases/tag/v0.8.1)

[中文](README.md) · [Try it in your browser](https://amano-tooko.github.io/cae-lanes/pocket/) · [Get the APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk) · [Build & test](BUILD.md) · [Checksums](RELEASE.md)

Version 0.9.0 supports English and Simplified Chinese in the web studio and Android. Open `?lang=en` or use the header language button. Project names, inputs, units and results are preserved. Local text commands still use Chinese rules. The released v0.8.0 APK has a Chinese interface. The [main viewer](https://amano-tooko.github.io/cae-lanes/) still replays precomputed CalculiX data. The browser trial runs the local solver and has no workstation connection.

The [standalone start page](https://caepocket.cn/?lang=en) loads the studio on demand. For offline use, save the full copy under **My projects**. Local drafts stay with their origin. To keep a private copy of existing data, load the studio and use **Export local backup**. The backup preserves raw journals for recovery. Cross-device import is planned. See the [upgrade and regression notes](NEXT-01.md).

## Updating and getting started

If you use the signed v0.8.1 Beta, finish pending jobs, export important results, then open the v0.9.0 APK and choose **Update**. Keep the app installed and its local data intact. Reopen your projects after the update. If Android reports a signature conflict, check the [package and certificate](RELEASE.md). A test key cannot update the public Beta.

Pair the new app with the v0.9.0 workstation. If you are staying on v0.8.0, keep its [APK](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.0/CAE-Pocket-beta.apk) and [matching workstation instructions](https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.en.md). Do not rely on a downgrade for recovery.

Open `build/pages/pocket/index.html`. Choose **Start modeling** for a blank 2D model, **Try a simulation** for an editable plate, or **Get Android** to download the released Beta. Use **My projects** to reopen or rename projects saved in this browser. The Android app stores its own projects.

In the plate example, change the traction, then choose Mesh → 48 → Solve 4 levels. Use the same mesh when comparing results. The axial bar runs locally. Append `#replay` or `?case=two-hole` for the diagnostic two-hole field generated at build time. See [pairing and verification](DUAL.md) for the optional workstation.

## First solve

1. Check the [APK digest and signing certificate](RELEASE.md) before opening the downloaded file. The Beta has its own package ID, `org.caelanes.pocket.beta`. You can keep the lab app alongside it. Drafts are separate. Android API 26 is the minimum for installation. Use a current WebView with WebAssembly, WebGL 2 and DecompressionStream.
2. Choose 三维轴拉 (axial test) and 三级求解 (three meshes). The 60 × 20 × 10 mm bar has E = 200000 MPa, ν = 0, a clamped left end and a 2000 N axial load. Check the mean end displacement of 0.003 mm, uniform 10 MPa stress and 3 N·mm strain energy. Tap the field to probe an element and nearby node.
3. Try 二维开孔板 or 模板与专项 → 新建长板示例 (center hole). The 300 × 100 × 1 mm plate has a 20 mm bore. Open 划分网格, refine the bore and run the four meshes. At constant 1000 N full-end force, doubling thickness halves the nominal stress and roughly halves the bore stress. At constant 10 MPa end traction, the total force doubles and bore stress should stay about the same.
4. Choose ＋ 新工程 for a blank sketch. Draw a thin plate, select 边界 (boundaries), 网格 (mesh), then 全域仿真 (solve). The plane-stress model supports partial edges, vertices and bore walls. Only closed, valid outlines can be solved. For detailed geometry and units, see the [2D](../../tools/canvas_abc/free/README.md) and [3D](../../tools/canvas_abc/solid/README.md) references in Chinese.

<p><img height="335" src="media/android-plate.png" alt="Android plate with refined mesh"> <img height="335" src="media/android-bar.png" alt="Android axial bar probe"> <img height="335" src="media/static-displacement.gif" alt="Magnified transverse deformation"></p>

The first two screenshots come from an offline Android 14 emulator. In the browser animation the bar load changes to Fx = 0 and Fz = −400 N. The slider scales a static displacement field up to 160×. This bending result is diagnostic and has not reached mesh convergence.

The local 3D solver supports a small box or straight Z extrusion with one fixed face and one loaded face. It uses linear tetrahedra and a 1750-node limit. STL surfaces may be viewable without being solvable. Editing retires the current result. Project storage is local to the app or browser origin. Clearing data can erase it. Export important fields before uninstalling. A result summary cannot restore a whole project.

## Optional workstation

Use the [Windows kit](WORKSTATION.md) for QR pairing over your trusted LAN. The following source-based instructions cover the private tunnel option.

Follow [BUILD.md](BUILD.md) using the v0.9.0 source. For a simple bar, run `python -B tools/canvas_abc/station.py --phone-port 14828` on your computer. Set up private forwarding as described in [DUAL.md](DUAL.md). Only scanning requests camera access. You can also open a QR image or enter the one-time code.

For a registered multi-face STEP benchmark use these commands instead, from the source root in PowerShell. Choose a new output directory for each benchmark.

```powershell
python -B tools/canvas_abc/solid/bar.py build/bar --verify
$session = [guid]::NewGuid().ToString('N')
python -B tools/canvas_abc/desktop.py serve $session --solids --fixture build/bar/bar.json --phone --phone-port 14828 --minutes 60
```

Open the printed `/pair` URL on the computer and follow the desktop link to `/solid`. Privately forward only the mobile port 14828 to the same loopback port on the computer. Keep the management port private. Scan or enter the current port-code in 工作站连接. The app does not set up forwarding. Without a tunnel, use the computer UI and manually transfer a result JSON to 三维工况 / 回放. Keep pairing codes and files private. Jobs may continue after polling stops. Use `resume` in place of `serve` with the same session ID, pair again and retrieve the job.

Select 工作站 · 多面耦合. The generated 20 × 8 × 4 mm STEP bar has two fixed faces and two rigidly coupled faces. The 0.02 mm axial reference-point displacement, E = 1000 MPa and ν = 0 give a linear reference of 32 N and 1 MPa. Check this first. Geometric nonlinearity is a separate run. Register only trusted local geometry. The workstation sends geometry and fields to the paired client.

Numerical checks, convergence and independent comparisons have separate status. A replay verifies file structure and parameters only. A single registered mesh does not establish convergence. Peak stresses, contact, plasticity, failure and structural safety are outside this Beta’s validation scope.
