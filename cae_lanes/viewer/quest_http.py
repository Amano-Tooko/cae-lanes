"""Quest Quick API. Dedicated local workspace, no plan edits or inbox reads."""

from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode
import json, os, re, sys, time, uuid
from .worker import STEPS


def request(port, api, query=None, body=None):
    conn = HTTPConnection("127.0.0.1", int(port), timeout=20)
    route = "/api/" + api + ("?" + urlencode(query) if query else "")
    try:
        conn.request(
            "POST" if body is not None else "GET",
            route,
            json.dumps(body) if body is not None else None,
            {
                "x-quest-token": os.environ["QUEST_TOKEN"],
                "Content-Type": "application/json",
            },
        )
        r = conn.getresponse()
        if r.status not in (200, 201, 202):
            raise RuntimeError(f"Quest {api} HTTP {r.status}")
        return json.loads(r.read())
    finally:
        conn.close()


def execute(root, port, workspace):
    ws = workspace.resolve().as_posix()
    caps = request(port, "ping")["capabilities"]
    if not all(caps.get(k) for k in ("nodeWait", "requestId", "guardedCancel")):
        raise RuntimeError("Quest needs nodeWait, requestId and guardedCancel")
    # Commands are constant apart from the interpreter and seven hard-coded names.
    py = sys.executable
    if re.search(r'["%&!|^<>$\x60\r\n]', py):
        raise ValueError("Unsupported interpreter path")
    folder = workspace / ("cae-" + root.name)
    folder.mkdir()
    (folder / "stage.py").write_text(
        "import sys,pathlib\nsys.path.insert(0,"
        + repr(str(Path(__file__).resolve().parents[2]))
        + ")\nfrom cae_lanes.viewer.worker import run\nrun(pathlib.Path("
        + repr(str(root))
        + "),[sys.argv[1]])\n",
        encoding="utf8",
    )
    if os.name == "nt" and not re.fullmatch(r"[A-Za-z]:[\w.\\-]+", py):
        raise ValueError("Use a simple Windows interpreter path without spaces")

    def record(row):
        with (root / "receipts.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(row) + "\n")

    for step in STEPS:
        if (root / "cancel").exists():
            return
        path = root / (step + ".request")
        body = dict(
            title="cae-lanes " + step,
            command=(
                f"{py} stage.py {step}"
                if os.name == "nt"
                else f'"{py}" stage.py {step}'
            ),
            cwd=folder.as_posix(),
            success=f'"STAGE_OK_{step}"',
            expectMinutes=10,
            by="cae-lanes:viewer",
            autoFix=False,
            requestId=str(uuid.uuid4()),
        )
        with path.open("x") as fp:
            json.dump(dict(ws=ws, body=body), fp)
        receipt = request(port, "run", dict(ws=ws), body)
        record(dict(step=step, **receipt))
        if receipt.get("gate") == "pending-confirm" or not receipt.get("jobId"):
            raise RuntimeError(
                f"Quest {step}: "
                + str(receipt.get("gateId") or receipt.get("error") or "no jobId")
            )
        target = dict(node=receipt["nodeId"], jobId=receipt["jobId"])
        sent = False
        while True:
            if (root / "cancel").exists() and not sent:
                request(
                    port,
                    "cancel",
                    dict(ws=ws),
                    dict(**target, reason="Viewer cancellation"),
                )
                sent = True
            result = request(port, "node", dict(ws=ws, wait=2, **target))
            if result.get("jobId") != target["jobId"]:
                raise RuntimeError("Quest job changed")
            if not result.get("waitExpired") and result.get("status") not in (
                "running",
                "queued",
                "pending",
                "dispatched",
            ):
                break
            time.sleep(0.15)
        record(
            dict(
                step=step,
                **{
                    k: result.get(k)
                    for k in ("jobId", "status", "exitCode", "verdict", "detail")
                },
            )
        )
        if sent and result.get("status") in ("cancelled", "canceled", "failed"):
            return
        if (
            result.get("status") != "completed"
            or result.get("verdict") != "ok"
            or result.get("exitCode") != 0
            or not (root / (step + ".ok")).exists()
        ):
            raise RuntimeError(
                f"Quest {step}: {result.get('status')} {result.get('verdict')}"
            )
    if not json.loads((root / "result.json").read_text())["deliverable"]:
        raise RuntimeError("No verified report")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    try:
        execute(root, int(sys.argv[2]), Path(sys.argv[3]))
    except Exception as exc:
        if not (root / "error.txt").exists():
            (root / "error.txt").write_text(str(exc), encoding="utf8")
        raise
