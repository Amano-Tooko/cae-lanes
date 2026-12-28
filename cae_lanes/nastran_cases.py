"""Nastran preprocessing, isolated runs and result reports for Python, CLI and MCP."""

import csv
import json
import math
import os
import re
import tempfile
import time
from pathlib import Path

from . import nastran
from . import nastran_bdf as engine


def settings_for(options):
    target = options["target"]
    settings = dict(
        output_profile=options.get("output_profile", "OP2 + HDF5"),
        compact_ids=True,
        complete_nonlinear_properties=True,
        output_requests={
            key: "all" for key in ("displacement", "velocity", "acceleration", "stress")
        },
    )
    for key in ("spc_ids", "mpc_ids"):
        values = options[key]
        if not isinstance(values, list) or not all(type(i) is int and i > 0 for i in values):
            raise ValueError("请选择合法的约束集编号。")
        settings[key] = values
    if target == "Modal":
        settings.update(
            method=options["method"],
            modes=options["modes"],
            msglvl="1",
            v1=options["low"],
            v2=options["high"],
        )
    elif target == "Dynamic":
        loads = options["loads"]
        if not isinstance(loads, list) or not loads:
            raise ValueError("至少需要一条载荷。")
        duration = float(options["duration"])
        dt = float(options["dt"])
        if not all(math.isfinite(v) and v > 0 for v in (duration, dt)):
            raise ValueError("总时间和步长必须为有限正数。")
        fields = {
            "FORCE": {"grid", "cid", "x", "y", "z"},
            "MOMENT": {"grid", "cid", "x", "y", "z"},
            "GRAV": {"grid", "cid", "x", "y", "z"},
            "PRESSURE": {"elements", "direction_mode", "side", "x", "y", "z", "pressures"},
            "DISPLACEMENT": {"grid", "component"},
            "VELOCITY": {"grid", "component"},
        }
        for load in loads:
            if not isinstance(load, dict) or load.get("type") not in fields:
                raise ValueError("载荷类型无效。")
            if set(load) - fields[load["type"]] - {"type", "magnitude", "curve"}:
                raise ValueError("存在与载荷类型不匹配的字段。")
            if load["type"] == "PRESSURE":
                if load.get("direction_mode", "NORMAL") not in ("NORMAL", "FIXED"):
                    raise ValueError("压力方向应为 NORMAL 或 FIXED。")
                if load.get("side", "NORMAL") not in ("NORMAL", "REVERSE"):
                    raise ValueError("压力朝向应为 NORMAL 或 REVERSE。")
                corners = load.get("pressures", [])
                if not isinstance(corners, list) or len(corners) > 4:
                    raise ValueError("压力最多可指定 4 个角点值。")
            numbers = [float(load["magnitude"])]
            numbers.extend(float(load[k]) for k in ("x", "y", "z") if k in load)
            numbers.extend(float(v) for v in load.get("pressures", []))
            numbers.extend(v for pair in engine.parse_points(load["curve"], duration) for v in pair)
            if not all(math.isfinite(n) for n in numbers):
                raise ValueError("载荷和曲线必须为有限数值。")
        settings.update(
            physical_load_mode=True,
            physical_loads=loads,
            duration=options["duration"],
            dt=options["dt"],
            lgdisp=options["lgdisp"] is True,
        )
    else:
        raise ValueError("未知目标工况。")
    if target == "Dynamic" and type(options["lgdisp"]) is not bool:
        raise ValueError("lgdisp must be true or false.")
    if "output_requests" in options:
        settings["output_requests"] = options["output_requests"]
    for key in (
        "physical_dampers",
        "physical_winds",
        "local_coordinate_systems",
        "output_selection",
        "rebuilt_constraint_sets",
        "displacement_constraints",
    ):
        if key in options:
            settings[key] = options[key]
    allowed = {
        "target",
        "spc_ids",
        "mpc_ids",
        "output_profile",
        "output_requests",
        "output_selection",
        "local_coordinate_systems",
        "rebuilt_constraint_sets",
        "displacement_constraints",
    }
    if target == "Dynamic":
        allowed.update(("loads", "duration", "dt", "lgdisp", "physical_winds", "physical_dampers"))
    else:
        allowed.update(("method", "modes", "low", "high"))
    unknown = set(options) - allowed
    if unknown:
        raise ValueError("Unsupported options: " + ", ".join(sorted(unknown)))
    return settings


def preprocess(bdf, options=None, output=None):
    """Inspect a single deck, or write a new one with explicit analysis settings."""
    path = Path(bdf)
    text = path.read_text(encoding="utf-8-sig")
    case, bulk = engine.split_model(text)
    if any(re.match(r"^\s*INCLUDE\b", line, re.I) for line in case + bulk):
        raise ValueError("Expand INCLUDE files before converting a single deck.")
    if options is None:
        match = re.search(r"^\s*SOL\s+(\d+)\b", "\n".join(case), re.I | re.M)
        info = dict(
            sol=match[1] if match else "?",
            constraints=engine.constraint_inventory(case, bulk),
            nodes=sum(engine.card_name(line) == "GRID" for line in bulk),
        )
        from .nastran_cards import inventory
        info.update(inventory(bulk))
        try:
            mesh = engine.read_bdf_view_geometry(path)
            info.update(
                bounds=mesh["bounds"],
                elementCounts=mesh["element_counts"],
                edgeCount=len(mesh["edges"]),
                missing=mesh["missing_edge_count"],
            )
        except ValueError as exc:
            info["note"] = str(exc)
        return info
    if not output or Path(output).suffix.lower() != ".bdf":
        raise ValueError("Specify a new .bdf output file.")
    if not isinstance(options, dict):
        raise ValueError("Options must be a JSON object.")
    try:
        settings = settings_for(options)
        report = engine.convert_modal_dynamic(path, output, options["target"], settings)
    except (TypeError, OverflowError) as exc:
        raise ValueError("Invalid conversion setting: %s" % exc) from exc
    except KeyError as exc:
        raise ValueError("Missing option: %s" % exc.args[0]) from exc
    return dict(bdf=str(Path(output).resolve()), report=report)


def prepare(data, root, name=""):
    """Snapshot a complete deck. Avoid localized paths and stale solver artifacts."""
    body = b"\n".join(line.split(b"$", 1)[0] for line in data.lstrip(b"\xef\xbb\xbf").splitlines())
    if re.search(rb"^\s*(INCLUDE\b|ASSIGN\b|ALTER\b|COMPILE\b|RESTART\b)", body, re.M | re.I):
        raise ValueError("独立工况不接收外部文件、重启动或自定义 DMAP，请先整理为完整 BDF。")
    sol = re.search(rb"^\s*SOL\s+(101|103|400)\b", body, re.I | re.M)
    if not sol or not all(
        re.search(p, body, re.M | re.I)
        for p in (rb"^\s*CEND\b", rb"^\s*BEGIN\s+BULK\b", rb"^\s*ENDDATA\b")
    ):
        raise ValueError("请使用含 CEND、BEGIN BULK、ENDDATA 的 SOL 101、103 或 SOL 400 文件。")
    base = Path(root).expanduser().resolve()
    if os.name == "nt" and not re.fullmatch(r"[A-Za-z]:[\\A-Za-z0-9_ .-]+", str(base)):
        raise ValueError("MSC 2020 需要英文工作路径，请选择本地纯英文目录。")
    base.mkdir(exist_ok=True, parents=True)
    folder = Path(
        tempfile.mkdtemp(
            prefix=time.strftime("%Y%m%d_%H%M%S_") + "SOL" + sol[1].decode() + "_", dir=str(base)
        )
    )
    (folder / "model.bdf").write_bytes(data)
    record(folder, dict(name=name, sol=sol[1].decode(), verdict="ready"))
    return folder


def record(folder, state):
    tmp = folder / "case.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(folder / "case.json")


def results(path, node=None):
    from .nastran_results import read_h5

    path = Path(path)
    if path.suffix.lower() == ".op2":
        return nastran.read_op2(str(path), node)
    return read_h5(path, node)


def series(result):
    for key in ("displacements", "modes", "stresses"):
        for table in result.get(key, []):
            if table.get("history"):
                yield key, table


def summary(res):
    lines = ["读取器  " + res["reader"]]
    for kind, t in series(res):
        prefix = "子工况 %s  ·  %d 帧  " % (t["subcase"], t["ntimes"])
        loc = "第 %s 帧" % t["frame"]
        if "time" in t:
            loc += "   t = %.7g" % t["time"]
        if "mode" in t:
            loc = "第 %s 阶（归一化振型）" % t["mode"]
        if kind == "modes":
            lines.append(prefix + "模态结果，振型幅值不代表实际位移")
            for r in t["history"]:
                lines.append(
                    "    第 %s 阶    %s 周期/时间单位"
                    % (
                        r.get("mode", r["frame"]),
                        "%.8g" % r["frequency"] if "frequency" in r else "频率未知",
                    )
                )
        elif kind == "stresses":
            lines.append(
                prefix
                + "%s   %s = %.7g   EID %s   %s"
                % (t["name"], t["peak_kind"], t["peak"], t["peak_eid"], loc)
            )
        else:
            lines.append(
                prefix
                + "最大 |U| = %.8g   GRID %s   %s"
                % (t["max_translation"], t["max_translation_node"], loc)
            )
            watch = [r for r in t["history"] if "node" in r]
            if watch:
                r = max(watch, key=lambda x: x["node"]["translation"])
                lines.append(
                    "    监测 GRID %s   最大 |U| = %.8g   第 %d 帧"
                    % (r["node"]["id"], r["node"]["translation"], r["frame"])
                )
    if not list(series(res)):
        lines.append("未读取到支持的结果表，请核对工况输出请求。")
    lines.extend(res.get("notes", []))
    lines.extend(t["name"] + "  " + t["error"] for t in res["stresses"] if "error" in t)
    return "\n".join(lines)


def write_csv(path, res):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            "table subcase frame time mode frequency max_U GRID Ux Uy Uz watch_GRID watch_U watch_Ux watch_Uy watch_Uz stress EID stress_kind".split()
        )
        for kind, t in series(res):
            for r in t["history"]:
                watch = r.get("node", {})
                writer.writerow(
                    [
                        t.get("name", kind),
                        t["subcase"],
                        r["frame"],
                        r.get("time"),
                        r.get("mode"),
                        r.get("frequency"),
                        r.get("max_translation"),
                        r.get("max_translation_node"),
                        *r.get("max_translation_xyz", [None] * 3),
                        watch.get("id"),
                        watch.get("translation"),
                        *watch.get("xyz", [None] * 3)[:3],
                        r.get("peak"),
                        r.get("peak_eid"),
                        r.get("peak_kind"),
                    ]
                )


def solve(folder, exe, node=None, timeout=7200):
    folder = Path(folder).resolve()
    state = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    if state["verdict"] != "ready":
        raise ValueError("每个工况仅提交一次，请新建副本后求解")
    with (folder / "submitted").open("x") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    state.update(verdict="running", exe=str(exe), node=node)
    record(folder, state)
    report = ["CAE Lanes   /   SOL " + state["sol"] + "   /   " + state["name"], str(folder)]
    main = None
    try:
        run = nastran.execute(
            str(folder / "model.bdf"),
            workdir=str(folder),
            timeout=timeout,
            extra_args=["scr=yes", "sdir=."],
            nastran_exe=str(exe),
        )
        state.update(run)
        report += [
            nastran.f06_summary_text(run.get("f06") or {}),
            run.get("note", ""),
            (run.get("f06") or {}).get("note", ""),
        ]
        if run["verdict"] == "ok":
            for k in ("h5", "op2"):
                if k not in run["artifacts"]:
                    continue
                try:
                    res = results(run["artifacts"][k]["path"], node)
                    report.append(summary(res))
                    if node is not None and not any("node" in t for _, t in series(res)):
                        report.append("监测节点 GRID %s 不在此结果表中" % node)
                    write_csv(folder / ("history_" + k + ".csv"), res)
                    if main is None or len(list(series(res))) > len(list(series(main))):
                        main = res
                        state["preferred"] = k
                except Exception as exc:
                    report.append(k + " 读取失败  " + str(exc))
            if not main or not list(series(main)):
                report.append("求解已结束，未提取到有效结果。请检查输出控制。")
        else:
            report.append(run.get("console_tail", ""))
    except Exception as exc:
        state.update(verdict="unknown", note=str(exc))
        report.append(str(exc))
    finally:
        record(folder, state)
        text = "\n".join(line for line in report if line)
        (folder / "report.txt").write_text(text, encoding="utf-8-sig")
    return state, main, text


def main():
    import argparse

    from . import config

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["inspect", "create", "convert", "solve", "run"])
    ap.add_argument("bdf", type=Path)
    ap.add_argument("--options", type=Path)
    ap.add_argument("--output")
    ap.add_argument("--root", default=str(Path.home() / "CAE-Lanes" / "jobs"))
    ap.add_argument("--exe", default=config.NASTRAN_EXE)
    ap.add_argument("--node", type=int)
    args = ap.parse_args()
    if args.action == "run":
        from .nastran_workflow import workflow

        if args.output:
            ap.error("run uses --root for job directories")
        if args.bdf.suffix.lower() == ".txt":
            if args.options:
                ap.error("Text templates specify their analysis")
            plan = dict(description=args.bdf.read_text(encoding="utf-8-sig"))
        else:
            plan = dict(model=json.loads(args.bdf.read_text(encoding="utf-8-sig")))
            if args.options:
                plan["options"] = json.loads(args.options.read_text(encoding="utf-8-sig"))
        result = workflow(**plan, execute=True, root=args.root, exe=args.exe, node=args.node)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["verdict"] == "ok" and result["analysis"]["complete"] else 1
    if args.action == "create":
        from .nastran_create import create
        if not args.output:
            ap.error("create requires a model JSON and --output")
        model = json.loads(args.bdf.read_text(encoding="utf-8-sig"))
        opts = json.loads(args.options.read_text(encoding="utf-8-sig")) if args.options else None
        print(json.dumps(create(model, args.output, opts), ensure_ascii=False, indent=2))
        return 0
    if args.action == "solve":
        folder = prepare(args.bdf.read_bytes(), args.root, args.bdf.name)
        state, _, text = solve(folder, args.exe, args.node)
        print(text)
        return 0 if state["verdict"] == "ok" else 1
    if args.action == "convert" and not (args.options and args.output):
        ap.error("convert requires --options and --output")
    options = (
        json.loads(args.options.read_text(encoding="utf-8-sig"))
        if args.action == "convert"
        else None
    )
    if args.action == "convert" and not isinstance(options, dict):
        ap.error("Options must be a JSON object")
    print(json.dumps(preprocess(args.bdf, options, args.output), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
