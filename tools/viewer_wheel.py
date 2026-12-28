"""Build the release wheel in an isolated staging tree. No upload."""

from pathlib import Path
import os, sys, subprocess, shutil, zipfile, tempfile, re
from urllib.request import urlopen
from playwright.sync_api import sync_playwright


def main():
    out = Path("build/check-wheel").resolve()
    out.mkdir(parents=True, exist_ok=True)
    python = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        paths = (
            subprocess.check_output(
                [
                    "git",
                    "ls-files",
                    "-z",
                    "cae_lanes", "viewer_demo", "examples/local_response",
                    "examples/nastran_buckling", "examples/nastran_dynamics",
                    "pyproject.toml", "MANIFEST.in", "server.json", "DEPENDENCIES.md",
                    "LICENSE", "README.md", "README.zh.md",
                ]
            )
            .decode()
            .split("\0")
        )
        files = [Path(p) for p in paths if p]
        for f in files:
            (src / f).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(f, src / f)
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        def run(*args, cwd=tmp):
            subprocess.run(
                [str(python), "-m", "pip", "--disable-pip-version-check", *args],
                check=True,
                cwd=cwd,
                env=env,
            )

        run(
            "wheel",
            "--no-index",
            "--no-deps",
            "--no-build-isolation",
            "--wheel-dir",
            str(out),
            ".",
            cwd=src,
        )
        # The registry manifest can lag a GitHub-only source release.
        version = re.search(r'^__version__ = "([^"]+)"', (src / "cae_lanes/__init__.py").read_text("utf8"), re.M)[1]
        wheel, = out.glob(f"cae_lanes-{version}-*.whl")
        with zipfile.ZipFile(wheel) as z:
            assert (
                sum(n.startswith("cae_lanes/viewer/demo/") for n in z.namelist()) == 22
            )
            assert "cae_lanes/viewer/response/volume.js" in z.namelist()
            assert "cae_lanes/local_response/Branch3D.java" in z.namelist()
            assert not any(n.startswith("tools/") for n in z.namelist())
        run("install", "--no-index", "--no-deps", "--force-reinstall", str(wheel))
        cli = python.with_name(
            "cae-lanes-viewer.exe" if os.name == "nt" else "cae-lanes-viewer"
        )
        env["CAE_CCX_EXE"] = "not-installed-ccx"
        env["PATH"] = (
            str(python.parent) + os.pathsep + env.get("SystemRoot", "") + "/System32"
        )
        check = subprocess.check_output(
            [
                str(python),
                "-I",
                "-c",
                "from importlib.util import find_spec; import cae_lanes.viewer; assert all(not find_spec(k) for k in ('gmsh','build123d','tools')); print('isolated')",
            ],
            cwd=tmp,
            env=env,
        )
        proc = subprocess.Popen(
            [str(cli), "--port", "0", "--jobs", str(Path(tmp) / "jobs")],
            cwd=tmp,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        try:
            url = proc.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:")
            with sync_playwright() as pw:
                b = pw.chromium.launch(channel="chrome")
                page = b.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url)
                page.wait_for_selector("[data-ready=beam4]")
                page.click("#plateEntry")
                page.wait_for_selector("[data-ready=plate6]")
                page.click("#edit")
                page.click("#submit")
                page.wait_for_selector("#close:enabled")
                assert "ccx" in page.locator("#estimate").text_content(), page.locator(
                    "#estimate"
                ).text_content()
                assert not errors, errors
                b.close()
            print("WHEEL_OK", wheel.name, wheel.stat().st_size, check.decode().strip())
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
