"""Build the companion canvas required by the local Pocket workstation."""
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[1]
OUT = ROOT / "build/abc"
PAGE = OUT / "机械画布.html"


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    pages = {name: (SOURCE / name / "index.html").read_text("utf-8") for name in "abc"}
    for name, content in pages.items():
        assert "canvasABC" in content and "abc-change" in content, name
    shell = (SOURCE / "home.html").read_text("utf-8")
    shell = shell.replace("/*__STYLES__*/", (SOURCE / "home.css").read_text("utf-8"))
    shell = shell.replace("/*__SCRIPT__*/", (SOURCE / "home.js").read_text("utf-8"))
    payload = json.dumps(pages, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    assert shell.count("/*__EDITORS__*/{}") == 1
    page = shell.replace("/*__EDITORS__*/{}", payload)
    if (OUT/'fem/plane.wasm').is_file():
        from fem.bundle import attach
        page=attach(page)
    PAGE.write_text(page, "utf-8", newline="\n")
    print("Canvas", PAGE.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
