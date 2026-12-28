"""Render real transient frames or a single sinusoidally animated normal mode."""

import math
import time
from pathlib import Path

import h5py
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .nastran import DISP_KEY, EIGENVECTOR_KEY, NastranError
from .nastran_results import domains, get_rows, slices


def render(
    bdf, h5, out, mode=None, subcase=None, frames=24, duration=80, elev=24, azim=-60, rotate="none"
):
    from .nastran_bdf import read_bdf_view_geometry

    t0 = time.monotonic()
    out = Path(out).resolve()
    if out.suffix.lower() != ".gif":
        raise NastranError("输出文件扩展名应为 .gif")
    mesh = read_bdf_view_geometry(Path(bdf))
    points = {int(k): v for k, v in mesh["points"].items()}
    index = {n: i for i, n in enumerate(points)}
    edges = [(index[a], index[b]) for a, b, _ in mesh["edges"] if a in index and b in index]
    if not edges:
        raise NastranError("未找到可显示的网格边")
    xyz = np.array(list(points.values()))
    axes = {int(k): np.asarray(v["axes"]) for k, v in mesh["coordinate_frames"].items()}
    cd = {int(k): int(v) for k, v in mesh["grid_cd"].items()}
    angle, tilt = np.radians([azim, elev])
    c, s = math.cos(angle), math.sin(angle)
    proj = np.array([[-s, c, 0], [c * math.sin(tilt), s * math.sin(tilt), -math.cos(tilt)]]).T
    if rotate in ("x90", "x-90"):
        sign = 1 if rotate == "x90" else -1
        proj = np.array([[1, 0, 0], [0, 0, sign], [0, -sign, 0]]) @ proj
    with h5py.File(str(h5), "r") as f:
        meta = domains(f)
        modal = mode is not None or DISP_KEY not in f
        key = EIGENVECTOR_KEY if modal else DISP_KEY
        if key not in f:
            raise NastranError("找不到所选结果 " + key)
        ds = f[key]
        spans = slices(ds)
        ids = [
            d
            for d in spans
            if (mode is None or meta[d].get("mode") == int(mode))
            and (subcase is None or meta[d]["subcase"] == int(subcase))
        ]
        if not ids:
            raise NastranError("找不到指定子工况或振型阶次")
        if len({meta[d]["subcase"] for d in ids}) > 1:
            raise NastranError("结果有多个子工况，请指定 subcase")
        count = min(100, max(4, int(frames)))
        if modal:
            ids = ids[:1]
        elif len(ids) > count:
            ids = [ids[i] for i in np.linspace(0, len(ids) - 1, count, dtype=int)]

        def offsets(d):
            rows = get_rows(ds, spans[d])
            u = np.zeros_like(xyz)
            seen = set()
            for nid, v in zip(rows["ID"], np.column_stack([rows[k] for k in "XYZ"])):
                n = int(nid)
                if n not in index:
                    continue
                if cd[n] not in axes:
                    raise NastranError("无法变换 GRID %d 的输出坐标系" % n)
                u[index[n]] = v @ axes[cd[n]]
                seen.add(n)
            if len(seen) != len(index):
                raise NastranError("结果未覆盖模型全部节点，请核对 BDF 与结果并输出全部节点")
            if not np.isfinite(u).all():
                raise NastranError("结果包含非有限位移值")
            return u

        amp = max(np.linalg.norm(offsets(d), axis=1).max() for d in ids)
        if amp <= 0:
            raise NastranError("平动分量均为零，无法生成变形动画")
        factor = 0.115 / amp
        raw = xyz @ proj
        center = (raw.max(axis=0) + raw.min(axis=0)) * 0.5
        scale = min(np.array([804, 396]) / (np.ptp(raw, axis=0) + 0.26))
        base = (raw - center) * scale + [440, 272]
        static = len(ids) == 1 and not modal
        if modal:
            phases = [(ids[0], math.sin(i * 2 * math.pi / count)) for i in range(count)]
        elif static:
            phases = [(ids[0], v) for v in np.linspace(0, 1, count)]
        else:
            phases = [(d, 1.0) for d in ids]
        images = []
        try:
            font = ImageFont.truetype("consola.ttf", 17)
        except OSError:
            font = ImageFont.load_default()
        for i, (d, weight) in enumerate(phases):
            u = offsets(d)
            moved = base + u @ proj * (weight * factor * scale)
            im = Image.new("RGB", (880, 540), "#101d2a")
            pen = ImageDraw.Draw(im)
            item = meta[d]
            head = (
                "MODE %s   %.6g cycles/unit time   |   normalized shape"
                % (item.get("mode", d), item["frequency"])
                if modal and "frequency" in item
                else (
                    "MODE %s   |   normalized shape" % item.get("mode", d)
                    if modal
                    else "STATIC   |   synthetic ramp"
                    if static
                    else "TRANSIENT   |   t = %s" % item.get("time", "domain %s" % d)
                )
            )
            pen.text(
                (24, 18), "cae-lanes    /    MSC Nastran    /    " + head, font=font, fill="#e1eef8"
            )
            pen.line((24, 52, 856, 52), fill="#314962")
            for pts, color, width in [(base, "#44566e", 1), (moved, "#51dfca", 2)]:
                xy = list(map(tuple, pts))
                for a, b in edges:
                    pen.line([xy[a], xy[b]], fill=color, width=width)
            pen.text(
                (24, 504),
                "SUBCASE %s     %03d / %03d     amplified display    |    %s"
                % (
                    item["subcase"],
                    i + 1,
                    len(phases),
                    "phase factor %+.3f" % weight
                    if modal
                    else "max |U| %.6g" % np.linalg.norm(u, axis=1).max(),
                ),
                font=font,
                fill="#9ebcd2",
            )
            images.append(
                im.convert("P", palette=getattr(Image, "Palette", Image).ADAPTIVE, colors=64)
            )
    out.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        str(out),
        save_all=True,
        append_images=images[1:],
        loop=0,
        duration=max(20, int(duration)),
        disposal=2,
        optimize=False,
    )
    return dict(
        ok=True,
        gif=str(out),
        bytes=out.stat().st_size,
        frames=len(images),
        nodes=len(xyz),
        edges=len(edges),
        seconds=time.monotonic() - t0,
        prep=dict(
            synthesized=modal or static,
            frames=len(images),
            source=key,
            mode=item.get("mode"),
            note="单阶正弦振型示意，非物理时程"
            if modal
            else "静态线性插值"
            if static
            else "实际结果帧，等间隔播放",
        ),
    )
