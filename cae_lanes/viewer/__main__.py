"""Explicit loopback entry point. Only fixed assets and numeric studies are accepted."""

import argparse
import gzip
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .pack import WEB, dump
from .worker import STEPS, validate


class Jobs:
    def __init__(self, root, quest):
        self.root = root
        self.quest = quest
        self.items = {}
        self.cancelled = set()
        self.remote = set()
        self.lock = threading.Lock()

    def start(self, job):
        validate(job)
        use = job.get("quest")
        if use and not self.quest:
            raise ValueError("Quest unavailable")
        with self.lock:
            if any(proc.poll() is None for proc in self.items.values()):
                raise ValueError("Another job is running")
            key = secrets.token_hex(12)
            folder = self.root / key
            folder.mkdir(parents=True)
            (folder / "input.json").write_text(dump(job))
            argv = [sys.executable, "-m", "cae_lanes.viewer.worker", str(folder)]
            if use and isinstance(self.quest, tuple):
                port, ws = self.quest
                self.remote.add(key)
                argv = [
                    sys.executable,
                    "-m",
                    "cae_lanes.viewer.quest_http",
                    str(folder),
                    str(port),
                    str(ws),
                ]
            elif use:
                argv = [
                    shutil.which("node"),
                    str(WEB.parent / "quest.mjs"),
                    str(self.quest),
                    sys.executable,
                    str(folder),
                    str(WEB.parents[2]),
                ]
            env = {**os.environ, "MPLBACKEND": "Agg"}
            if key not in self.remote:
                env.pop("QUEST_TOKEN", None)
            with (folder / "worker.log").open("wb") as f:
                self.items[key] = subprocess.Popen(
                    argv,
                    stdout=f,
                    stderr=f,
                    start_new_session=os.name != "nt",
                    env=env,
                )
            return {"id": key}

    def status(self, key, cancel):
        with self.lock:
            proc = self.items[key]
            folder = self.root / key
            if cancel and proc.poll() is None:
                if key in self.remote:
                    (folder / "cancel").touch()
                    return {"cancelling": True}
                self.cancelled.add(key)
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        capture_output=True,
                        check=True,
                    )
                else:
                    os.killpg(proc.pid, signal.SIGTERM)
            code = proc.poll()
            state = {
                s: (
                    "ok"
                    if (folder / (s + ".ok")).exists()
                    else "running" if (folder / (s + ".start")).exists() else "waiting"
                )
                for s in STEPS
            }
            if (folder / "cancel").exists() and code == 0:
                self.cancelled.add(key)
            if key in self.cancelled:
                return dict(state=state, cancelled=True)
            receipts = []
            if (folder / "receipts.jsonl").exists():
                for line in (
                    (folder / "receipts.jsonl").read_text(encoding="utf8").splitlines()
                ):
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    receipts.append(
                        {
                            k: row[k]
                            for k in (
                                "step",
                                "nodeId",
                                "jobId",
                                "verdict",
                                "exitCode",
                                "gateId",
                            )
                            if k in row
                        }
                    )
            if code is None:
                return dict(state=state, receipts=receipts)
            for i, s in enumerate(STEPS):
                if (folder / (s + ".failed")).exists() or (
                    code and state[s] == "running"
                ):
                    state[s] = "failed"
                    for later in STEPS[i + 1 :]:
                        state[later] = "blocked"
                    break
            diag = folder / "diagnostic.json"
            if diag.exists():
                return dict(
                    state=state,
                    receipts=receipts,
                    result=json.loads(diag.read_text()),
                    diagnostic=True,
                )
            if code or not (folder / "result.json").exists() or state["report"] != "ok":
                error = folder / "error.txt"
                return dict(
                    state=state,
                    receipts=receipts,
                    error=(
                        error.read_text(encoding="utf8")[:500]
                        if error.exists()
                        else "Worker failed. See " + key + "/worker.log"
                    ),
                )
            return dict(
                state=state,
                receipts=receipts,
                result=json.loads((folder / "result.json").read_text()),
            )


class ViewerServer(ThreadingHTTPServer):
    def server_bind(self):
        # Windows SO_REUSEADDR can silently share another application's port.
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    def allowed(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        return (
            self.headers.get("Host") == host
            and self.headers.get("Origin", "http://" + host) == "http://" + host
            and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")
        )

    def send(self, body, mime="application/json", code=200, compressed=False):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        if compressed:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        name = self.path[1:].split("?", 1)[0] or "index.html"
        enabled = getattr(self.server, "responses", None) is not None
        if enabled and name in ("response", "response.js", "response.css", "volume.js"):
            if name == "response":
                # Share the shell, WebGL engine and controls. Never add solver data to the demo.
                name = "index.html"
                content = (WEB / name).read_bytes()
                content = re.sub(b'<script src="catalog[.]js[^"]*"></script>',
                                 b'<link rel="stylesheet" href="response.css">', content)
                content = re.sub(b'<script src="app[.]js[^"]*"></script>',
                                 b'<script src="volume.js"></script><script src="response.js"></script>', content)
            else:
                content = (WEB.parent / "response" / name).read_bytes()
        elif name in ("app.js", "render.js", "index.html", "style.css", "local.js", "icon.svg"):
            content = (WEB / name).read_bytes()
            if name == "index.html":
                content = content.replace(
                    b"</body>", b'<script src="local.js"></script></body>'
                )
            if name == "local.js":
                content = (
                    "const responseAvailable=" + dump(enabled) + ";"
                    + "const questAvailable=" + dump(bool(self.server.jobs.quest)) + ";\n"
                ).encode() + content
        elif re.fullmatch(r"(catalog|beam[0-4]|plate[0-6](ip)?|linear0|nl0)\.js", name):
            content = (self.server.demo / name).read_bytes()
        else:
            m = re.fullmatch(r"job([0-9a-f]{24})_[0-6](ip)?\.js", name)
            if not m or m[1] not in self.server.jobs.items:
                return self.send_error(404)
            f = self.server.jobs.root / m[1] / name
            if not f.is_file():
                return self.send_error(404)
            content = f.read_bytes()
        self.send(
            content,
            (
                "text/javascript"
                if name.endswith(".js")
                else mimetypes.guess_type(name)[0]
            ),
        )

    def do_POST(self):
        if (
            not self.allowed()
            or self.headers.get("X-CAE") != "viewer"
            or self.headers.get("Content-Type") != "application/json"
            or not self.headers.get("Origin")
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"] or 0)
            if not 0 < n <= 2500:
                raise ValueError("Invalid length")
            data = json.loads(self.rfile.read(n))
            if self.path in ("/response-data", "/response-volume"):
                volume = self.path == "/response-volume"
                raw = getattr(self.server, "volume" if volume else "responses", None)
                if raw is None:
                    return self.send_error(404)
                packed = getattr(self.server, "packed_volume" if volume else "packed_response", None)
                if packed and "gzip" in self.headers.get("Accept-Encoding", "").split(", "):
                    return self.send(packed, compressed=True)
                return self.send(raw)
            if self.path == "/run":
                result = self.server.jobs.start(data)
            elif self.path in ("/status", "/cancel"):
                result = self.server.jobs.status(data["id"], self.path == "/cancel")
            else:
                return self.send_error(404)
            self.send(dump(result).encode())
        except (
            OSError,
            TypeError,
            ValueError,
            KeyError,
            OverflowError,
            subprocess.SubprocessError,
        ) as exc:
            self.send(dump({"error": str(exc)}).encode(), code=400)


def main(argv=None, *, responses=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--demo",
        type=Path,
        default=(
            WEB.parent / "demo"
            if (WEB.parent / "demo/catalog.js").is_file()
            else WEB.parents[2] / "viewer_demo"
        ),
    )
    parser.add_argument(
        "--jobs", type=Path, default=Path.home() / ".cae-lanes" / "jobs"
    )
    parser.add_argument("--quest", type=Path)
    parser.add_argument("--quest-port", type=int)
    parser.add_argument("--quest-ws", type=Path)
    args = parser.parse_args(argv)
    backend = args.quest.resolve() if args.quest else None
    if args.quest_port is not None or args.quest_ws:
        if (
            args.quest
            or not args.quest_port
            or not 1 <= args.quest_port <= 65535
            or not args.quest_ws
            or not args.quest_ws.is_absolute()
            or not args.quest_ws.is_dir()
            or not os.environ.get("QUEST_TOKEN")
        ):
            parser.error(
                "Use --quest-port PORT --quest-ws ABSOLUTE_DIRECTORY with QUEST_TOKEN, without --quest"
            )
        backend = (args.quest_port, args.quest_ws.resolve())

    if not (args.demo / "catalog.js").is_file():
        parser.error("Supply --demo with the generated static directory")
    if args.quest and (
        not (args.quest / "tests/lib.mjs").is_file() or not shutil.which("node")
    ):
        parser.error("Quest source and Node.js required")
    http = ViewerServer(("127.0.0.1", args.port), Handler)
    if responses and "sbh" in responses:
        # Only load the large volume when that study is selected.
        http.volume = dump(responses["sbh"]).encode()
        http.packed_volume = gzip.compress(http.volume, compresslevel=2, mtime=0)
        responses = dict(responses, sbh={"lazy": True})
    http.responses = dump(responses).encode() if responses is not None else None
    if http.responses:
        http.packed_response = gzip.compress(http.responses, compresslevel=2, mtime=0)
        responses = None
    http.demo = args.demo.resolve()
    http.jobs = Jobs(args.jobs.resolve(), backend)
    print(f"http://127.0.0.1:{http.server_port}", flush=True)
    http.serve_forever()


if __name__ == "__main__":
    main()
