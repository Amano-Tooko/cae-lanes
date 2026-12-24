# -*- coding: utf-8 -*-
"""cae-lanes Case Space — built-in reproducible cases with availability check.

Usage:
    cae-lanes-cases            # list all cases + availability on this machine
    cae-lanes-cases --json     # machine-readable
    cae-lanes-cases <id>       # show one case in detail
"""
import json
import os
import sys


CASES = [
    {"id": "offline-demo", "title": "离线演示：波数 / 健康检查 / 特征值",
     "needs": [], "how": "cae-lanes-demo",
     "what": "纯 Python 跑一遍 k / health_check / eig / 工具清单，不用装任何商业软件。"},
    {"id": "doctor", "title": "环境自检：哪些商业软件就位",
     "needs": [], "how": "cae-lanes-doctor",
     "what": "检查 COMSOL / Abaqus / Creo / Nastran / PanaParaMesher / view3d 的路径和可选依赖。"},
    {"id": "cad-param", "title": "参数化建模：ABH 管 / 穿孔板 / 法兰管 → STEP/STL",
     "needs": ["build123d"], "how": "MCP 工具 cad_build；参考 examples/cad_3d",
     "what": "用 build123d 写尺寸、孔、槽，导出 STEP / STL；改参数重导即可。"},
    {"id": "mesh-refine", "title": "网格：gmsh 粗四面体 → PanaParaMesher 并行细化",
     "needs": ["PanaParaMesher"], "how": "MCP 工具 mesh_refine；参考 examples/mesh_refine",
     "what": "gmsh 出粗网格 → PanaParaMesher 分区细化 → 分区 .inp。"},
    {"id": "comsol-acoustics", "title": "COMSOL 2D 热黏声学（|p| 场）",
     "needs": ["COMSOL"], "how": "examples/acoustic_2d；MCP comsol_solve_cmd / comsol_read_csv",
     "what": "2D 无支管声学求解命令构建、CSV 取数、健康检查。"},
    {"id": "abaqus-static", "title": "Abaqus 静力分析（悬臂梁 / 支架）",
     "needs": ["Abaqus"], "how": "examples/abaqus_bracket；MCP abaqus_cmd / abaqus_check / judge_log",
     "what": "四段式命令构建、py2.7 静态检查、按日志文本判定、磁盘护栏。"},
    {"id": "plate-hole", "title": "Circular hole / stress concentration",
     "needs": ["CalculiX", "build123d", "gmsh", "matplotlib"],
     "how": "cae-lanes-plate study --out hole-study",
     "what": "STEP, Gmsh local refinement, CPS6 stress convergence, finite-width fit and optional Abaqus comparison."},
    {"id": "calculix-static", "title": "CalculiX open cantilever / mesh convergence",
     "needs": ["CalculiX"], "how": "cae-lanes-calculix study --out ccx-study --no-plot",
     "what": "C3D8I, 5 meshes, reaction and tip checks. Install cae-lanes[calculix] and omit --no-plot for charts."},
    {"id": "nastran-static", "title": "MSC Nastran 静力悬臂梁（CHEXA）→ f06/op2/h5 → 变形 GIF",
     "needs": ["Nastran", "pyNastran", "nastran-gif-tool"],
     "how": "examples/nastran_cantilever；MCP nastran_cmd / nastran_check / nastran_op2 / nastran_gif；CLI cae-lanes-nastran",
     "what": "SOL 101 悬臂梁 640 CHEXA / 1025 节点：f06 文本判定、OP2 位移/应力、HDF5→GIF。"},
    {"id": "creo-params", "title": "Creo 参数化改参 + 导出 STEP",
     "needs": ["Creo"], "how": "MCP 工具 creo_cmd（creoson, 端口 9056）",
     "what": "ensure / smoke / open / params-set / dims-set / mass / export-step。"},
    {"id": "view3d", "title": "3D 查看器：模型 / 结果丢到手机看",
     "needs": ["view3d"], "how": "MCP 工具 view3d_drop / view3d_list / view3d_clean",
     "what": ".odb → 动画包；.vtk/.vtu 序列 → 动画；.stp/.step → stl；手机 / 浏览器看。"},
]


def _availability():
    """Return dict: requirement name -> bool (installed / reachable on this machine)."""
    try:
        from . import config as c
    except ImportError:
        import config as c
    from importlib.util import find_spec
    out = {"CalculiX": bool(c.ccx_command()), "gmsh": find_spec("gmsh") is not None,
           "matplotlib": find_spec("matplotlib") is not None}
    try:
        import build123d  # noqa: F401
        out["build123d"] = True
    except Exception:
        out["build123d"] = False
    try:
        out["COMSOL"] = os.path.exists(c.COMSOL_BATCH)
    except Exception:
        out["COMSOL"] = False
    try:
        out["Abaqus"] = os.path.exists(c.ABAQUS_RUN_ROOT)
    except Exception:
        out["Abaqus"] = False
    try:
        out["Creo"] = os.path.exists(c.CREO_EXE)
    except Exception:
        out["Creo"] = False
    try:
        out["Nastran"] = os.path.exists(c.NASTRAN_EXE)
    except Exception:
        out["Nastran"] = False
    try:
        import importlib.util as _ilu
        ok_py = _ilu.find_spec("pyNastran") is not None
        if not ok_py:
            ok_py = bool(getattr(c, "PYNASTRAN_SRC", "") and os.path.isdir(c.PYNASTRAN_SRC))
        out["pyNastran"] = ok_py
    except Exception:
        out["pyNastran"] = False
    try:
        out["nastran-gif-tool"] = os.path.exists(os.path.join(c.NASTRAN_GIF_TOOL, "gif_tool_v2.py"))
    except Exception:
        out["nastran-gif-tool"] = False
    try:
        out["PanaParaMesher"] = os.path.exists(c.PANA_EXE)
    except Exception:
        out["PanaParaMesher"] = False
    try:
        out["view3d"] = os.path.exists(c.VIEW3D_ROOT)
    except Exception:
        out["view3d"] = False
    return out


def list_cases():
    avail = _availability()
    rows = []
    for case in CASES:
        ok = all(avail.get(n, False) for n in case["needs"])
        rows.append(dict(case, ok=ok))
    return rows


def cases_text(case_id=None):
    rows = list_cases()
    if case_id:
        for r in rows:
            if r["id"] == case_id:
                return "\n".join([
                    "%s — %s" % (r["id"], r["title"]),
                    "needs: %s" % (", ".join(r["needs"]) or "nothing (offline)"),
                    "how:   %s" % r["how"],
                    "what:  %s" % r["what"],
                    "ready: %s" % ("yes" if r["ok"] else "no"),
                ])
        return "unknown case: %s (try one of: %s)" % (case_id, ", ".join(r["id"] for r in rows))
    lines = ["cae-lanes cases — %d built-in cases" % len(rows)]
    for r in rows:
        mark = "OK" if r["ok"] else "--"
        needs = ",".join(r["needs"]) or "offline"
        lines.append("  [%s] %-16s %-30s needs: %-28s how: %s" % (mark, r["id"], r["title"], needs, r["how"]))
    lines.append("")
    lines.append("Run `cae-lanes-doctor` to see paths; `cae-lanes-cases <id>` for details.")
    return "\n".join(lines)


def cases_main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if "--json" in argv:
        print(json.dumps(list_cases(), ensure_ascii=False, indent=2))
        return
    rest = [a for a in argv if not a.startswith("-")]
    print(cases_text(rest[0] if rest else None))


if __name__ == "__main__":
    cases_main()
