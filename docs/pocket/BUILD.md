# Build and verify CAE Pocket / 构建与验签

Use the same v0.9.0 checkout for the app, website and workstation. For the original release, use the v0.8.0 tag and its own build instructions. The Python wheel does not contain the app. Run commands from a clean repository root. Use a fresh output directory. The first setup downloads the named public build inputs. No commercial solver is required.

从源码根目录运行。首次显式准备 Zig、Three.js 和 Manifold，工具会校验两份前端归档。计算和绘图资源随应用打包，不依赖运行时 CDN。构建或打包不会自动连接设备。签名文件和密码仅由打包人保管。

## Web and shared assets

Use Python 3.11–3.13, Node.js with npm and Zig 0.13.0. If Zig is already on PATH it takes precedence over the local wheel. Use the specified version in a clean shell.

```sh
python -m pip install --target build/abc/wasmtool ziglang==0.13.0
npm cache add --ignore-scripts https://registry.npmjs.org/three/-/three-0.180.0.tgz
python -B tools/canvas_abc/prepare_three.py
python -B tools/canvas_abc/fem/compile.py
python -B tools/canvas_abc/build.py
python -B tools/canvas_abc/free/cad.py --fetch
python -B tools/canvas_abc/pages.py
python -B tools/canvas_abc/check_release.py
```

Open `build/pages/pocket/index.html` directly or serve `build/pages` on loopback. `pages.py` expects an absent destination. Use `--out build/another-site` to stage a second copy. Deploy only the staged site. The replay viewer at the root and `pocket/` share the project subpath. [GitHub Pages](../../.github/workflows/pages.yml) requires a manual run on main. No upload to PyPI or the MCP Registry is triggered by a GitHub release. `server.json` tracks the published registry package.

See [dependency notices](../../DEPENDENCIES.md). Do not distribute a development build made with `--local-step`. Direct STEP decoding has separate dependency and redistribution requirements. Register STEP on a local workstation instead.

For a Pocket-first domain use `python -B tools/canvas_abc/site_cn.py --archive build/caepocket-cn.zip` after preparing the shared assets. The [deployment guide](SITE-CN.md) covers separate hosting, compatibility URLs, offline checks and rollback. Keep the current project Pages workflow pointed at `build/pages`.

The default build contains no Pocket telemetry. [Optional Pages metrics and offline tests / 网页访问统计与离线回归](METRICS.md).

## Android Beta

Use JDK 17 (JAVA_HOME), Android SDK Platform 34 (ANDROID_HOME) and Build Tools 34.0.0 (override the directory name via BUILD_TOOLS if needed). For independent testing, create your own one-key PKCS12 store **outside the checkout**. Example in PowerShell, with the path set in advance and the password entered at the prompt.

```powershell
keytool -genkeypair -keystore $env:CAE_POCKET_KEYSTORE -storetype PKCS12 -alias pocket -keyalg RSA -keysize 3072 -validity 10950 -dname "CN=Local Pocket test"
```

For an existing signing identity, skip key creation. Supply `CAE_POCKET_KEYSTORE` and `CAE_POCKET_STOREPASS` from a secure local environment. The private key and store passwords must match. Never commit or upload the store, password, user profile, emulator or build tree.

```sh
python -B tools/canvas_abc/android/assemble.py --fetch-scanner
python -B tools/canvas_abc/android/assemble.py
python -B tools/canvas_abc/check_release.py --apk build/abc/android/CAE-Pocket-beta.apk
```

The scanner setup downloads ZXing Core 3.5.3, its Apache license and nv-websocket-client 2.14. The build verifies the pinned digests and ships attribution in assets/LICENSE. Keep all signing materials out of the repository.

The builder runs zipalign and apksigner checks, then writes the APK and `.apk.sha256` together. Check a downloaded asset with the Android SDK command below and compare the signer **and** file digest with [RELEASE.md](RELEASE.md). A rebuild may differ in timestamps and signing bytes. A local test signature cannot update a public Beta. See [Android app signing](https://developer.android.com/studio/publish/app-signing).

```sh
apksigner verify --verbose --print-certs CAE-Pocket-beta.apk
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('CAE-Pocket-beta.apk').read_bytes()).hexdigest())"
```

## Optional workstation and regression tests

For QR generation, install `qrcode==8.2` in the workstation environment. Manual code entry also works without it. See [station and test commands](DUAL.md). The QR test also requires Pillow and zxing-cpp. The new app uses a separate short-lived pairing API.

Install CalculiX separately and check that `ccx` is executable. On Windows use a native CAE_CCX_EXE or an existing WSL distribution with ccx (default Ubuntu, override CAE_CCX_DISTRO). The workstation tests use NumPy, SciPy and Gmsh. Browser tests also need build123d, Playwright and Chrome. A tested Gmsh version is 4.15.2. The [workstation walkthrough](README.en.md) and [中文教程](README.md) use only a generated bar.

```sh
python -m pip install numpy scipy gmsh==4.15.2 build123d playwright
python -m unittest discover -s tests
python -B tools/canvas_abc/test_pages.py
node tools/canvas_abc/free/test.cjs
node tools/canvas_abc/solid/test_mechanics.cjs
python -B tools/canvas_abc/free/browser.py
python -B tools/canvas_abc/free/cad_test.py
python -B tools/canvas_abc/solid/test_volume.py
python -B tools/canvas_abc/solid/test_coupled.py
python -B tools/canvas_abc/solid/bar.py build/check-bar --verify
python -B tools/canvas_abc/solid/browser.py
python -B tools/canvas_abc/solid/coupled_browser.py
python -B tools/canvas_abc/solid/crosscheck.py build/abc/solid/hole-wasm-360.json
```

On one Windows test host, the virtual-environment launcher reported `Wsl/E_ACCESSDENIED` on the ccx probe. Check `wsl.exe -d Ubuntu --exec which ccx` and `python -c "from cae_lanes.config import ccx_command; print(ccx_command(strict=True))"` in the intended environment. If the probe fails, use an authorized native ccx installation or run the workstation in the configured Linux environment. Offline app and browser calculations work without ccx.

### Isolated Android QA / 仅限隔离模拟器

Use a disposable CAE34 Android 14 AVD with updated WebView, 1080 × 2400 at 440 dpi, English system, airplane mode, and a dedicated ADB server on port 15073 restricted to `--one-device CAE-NO-USB`. Set ANDROID_ADB_SERVER_PORT=15073 and use only serial `emulator-5588`. Verify the AVD name before installing. The test app and app data may be restarted. Do not target personal devices. Use a clean app instance for each scripted start.

```sh
adb -P 15073 -s emulator-5588 emu avd name
adb -P 15073 -s emulator-5588 install build/abc/android/CAE-Pocket-beta.apk
python -B tools/canvas_abc/android/check_device.py emulator-5588 --avd CAE34 --solid --refine
```

For the extended Windows UI test start at the project list, with the same AVD configuration and an empty Download directory. The script exercises file export, restart, result invalidation, local refinement and an unconverged two-hole model. Review the [acceptance criteria](../../tools/canvas_abc/free/criteria.md) before the optional independent four-level CCX run.

```sh
python -B tools/canvas_abc/free/device.py
python -B tools/canvas_abc/free/compare.py build/abc/free/avd-offset.json build/offset --solve
```

### In-place update test / 正式包覆盖升级

Use a separate Windows Android lab with `sdk/`, `home/avd/CAE34.ini`, `home/avd/CAE34.avd/config.ini` and `temp/` under the lab directory. Close other lab previews first. The test creates a temporary CAEUpgrade34 data directory from the CAE34 hardware profile. It requires the [previous v0.8.1 Beta](https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.8.1/CAE-Pocket-beta.apk) and the matching signed v0.9.0 APK at `build/abc/android/CAE-Pocket-beta.apk`. A self-signed build cannot replace that package. Set the variables below to the lab directory and the original APK.

```powershell
python -B tools/canvas_abc/android/preview.py $env:CAE_ANDROID_LAB --upgrade-from $env:CAE_PREVIOUS_APK
```

Omit `--station` for an entirely offline upgrade check. The test installs the old APK, saves a bar and a refined plate in airplane mode, stops the app and installs the update with `-r`. It checks both installed hashes, UID, first installation time, saved fields, language changes, restart and recalculation. The optional station step disables airplane mode on the disposable emulator, pairs via a manual code and checks a three-mesh Gmsh + CalculiX run. Review screenshots in `build/upgrade-qa/` privately.

测试只操作临时模拟器，不使用日常手机。覆盖安装需要原签名。缺少配套工作站时去掉 `--station`，仍可核验离线存档、语言和计算。模拟器通过不能代表所有实体设备。

## Workstation kit

Use the same clean checkout and shared assets. Run `python -B tools/canvas_abc/pack_workstation.py build/CAE-Pocket-workstation.zip` with a fresh output path. The kit contains only the listed runtime files and a generated public frame. See [installation and scope](WORKSTATION.md).
