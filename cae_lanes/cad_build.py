# -*- coding: utf-8 -*-
"""cad_build —— 参数化 CAD 建模模板引擎（build123d，2026-11-11 立）。

定位：一次调用=一个完整零件（AI 传模板+参数，本模块生成 STP）。治两个问题：
① 发现性——不工具化 AI 不知道自己有 build123d 能力（曾幻觉调不存在的"3D建模MCP"）；
② 碎片化——原子化 CAD 操作（建Box/挤面/倒角）会碎成几十轮工具调用；模板法一步成件。

能力边界：本模板集覆盖常见参数化几何（声学黑洞管/穿孔板/法兰管）；复杂自由几何
请走 quest_run 跑 build123d 脚本（脚本车道），两级的分工 AI 都知道（工具描述里写明）。

依赖：build123d（可选依赖，pip install "cae-lanes[cad]"）；未安装时工具会给出安装提示。
"""
import math
import time
from pathlib import Path

# Public templates accept metres. build123d and the exported STEP use mm.
# Convert before modelling so tolerances are also applied at the correct scale.
def _mm(*lengths):
    return tuple(length * 1000.0 for length in lengths)

def _export(part, out_dir, name):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stp = out / f"{name}_{int(time.time())}.stp"
    from build123d import export_step
    export_step(part, str(stp))
    return str(stp)


def abh_duct(L=0.5, r_start=0.05, r_end=0.005, exponent=2.0, n_sections=24,
             out_dir="out/cad", name="abh_duct"):
    """幂律变截面管（声学黑洞 ABH 轮廓，实心体——流道轮廓由仿真侧取负）。

    r(x) = r_end + (r_start - r_end) * (1 - x/L)^exponent
    L=总长(m), r_start=入口半径, r_end=出口半径, exponent=幂指数(2=经典ABH)
    """
    from build123d import Circle, Pos, loft
    L, r_start, r_end = _mm(L, r_start, r_end)

    def r_at(x):
        return r_end + (r_start - r_end) * (1.0 - x / L) ** exponent

    sections = [Pos(0, 0, x) * Circle(r_at(x)) for x in
                [L * i / (n_sections - 1) for i in range(n_sections)]]
    part = loft(sections)
    return _export(part, out_dir, name)


def plate_holes(w=0.2, h=0.2, t=0.003, hole_d=0.008, nx=10, ny=10,
                margin=0.02, out_dir="out/cad", name="plate_holes", center_single=False):
    """穿孔板（板+方阵通孔，微穿孔吸声结构常用）。单位 m。
    w=宽, h=高(板面), t=厚度, hole_d=孔径, nx/ny=行列数, margin=边距。center_single=True 时单行/单列沿对应方向居中。
    """
    from build123d import Box, Cylinder, Pos, Rot
    w, h, t, hole_d, margin = _mm(w, h, t, hole_d, margin)

    plate = Box(w, t, h)
    px = (w - 2 * margin) / (nx - 1) if nx > 1 else 0
    pz = (h - 2 * margin) / (ny - 1) if ny > 1 else 0
    holes = None
    for i in range(nx):
        for j in range(ny):
            x = 0 if center_single and nx == 1 else -w / 2 + margin + i * px
            z = 0 if center_single and ny == 1 else -h / 2 + margin + j * pz
            c = Pos(x, 0, z) \
                * Rot(90, 0, 0) * Cylinder(hole_d / 2, t * 1.2)
            holes = c if holes is None else holes + c
    part = plate - holes
    return _export(part, out_dir, name)


def flange_duct(L=0.3, d_main=0.06, d_flange=0.12, t_flange=0.008,
                out_dir="out/cad", name="flange_duct"):
    """带两端法兰的直管段（台架/声管试验件）。单位 m。"""
    from build123d import Cylinder, Pos
    L, d_main, d_flange, t_flange = _mm(L, d_main, d_flange, t_flange)

    main = Cylinder(d_main / 2, L)
    f1 = Pos(0, 0, -L / 2 + t_flange / 2) * Cylinder(d_flange / 2, t_flange)
    f2 = Pos(0, 0, L / 2 - t_flange / 2) * Cylinder(d_flange / 2, t_flange)
    part = main + f1 + f2
    return _export(part, out_dir, name)


TEMPLATES = {
    "abh_duct": (abh_duct, "幂律变截面管(ABH声学黑洞轮廓,实心): L/r_start/r_end/exponent/n_sections"),
    "plate_holes": (plate_holes, "穿孔板(方阵通孔): w/h/t/hole_d/nx/ny/margin"),
    "flange_duct": (flange_duct, "法兰直管: L/d_main/d_flange/t_flange"),
}


def build(template, params=None, out_dir="out/cad", name=None):
    """统一入口：按模板名+参数字典建模出 STP，返回路径字符串。"""
    if template not in TEMPLATES:
        return {"error": f"未知模板 {template!r}", "available": list(TEMPLATES)}
    fn, _ = TEMPLATES[template]
    params = dict(params or {})
    name = name or template
    try:
        stp = fn(out_dir=out_dir, name=name, **params)
        return {"ok": True, "stp": stp, "template": template, "params": params,
                "hint": "复杂自由几何走 quest_run 跑 build123d 脚本（本模板集管参数化常用件）"}
    except ImportError as e:
        if 'build123d' in str(e):
            return {"ok": False, "template": template,
                    "error": '缺少可选依赖 build123d —— 安装: pip install "cae-lanes[cad]"（或 pip install build123d）'}
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "template": template}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "template": template}
