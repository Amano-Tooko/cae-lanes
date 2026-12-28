"""Frame-level Nastran results. No dependency on the desktop or viewer."""

import math

import numpy as np


def number(key):
    return int(key) if str(key).lstrip("-").isdigit() else str(key)


def frames(arr):
    a = np.asarray(arr.data)
    if np.iscomplexobj(a):
        raise ValueError("复数结果需要指定相位，未纳入实数峰值")
    if a.ndim == 2:
        a = a[None, :, :]
    if a.ndim != 3 or not all(a.shape):
        raise ValueError("无法识别的结果维度 %s" % (a.shape,))
    if getattr(arr, "is_sort1", True) is False:
        raise ValueError("需先将 SORT2 转为 SORT1")
    for i, data in enumerate(a):
        meta = dict(frame=i + 1)
        times = getattr(arr, "_times", None)
        code = getattr(arr, "analysis_code", None)
        if times is not None and i < len(times) and np.isfinite(times[i]):
            meta["axis"] = float(times[i])
            if code == 6:
                meta["time"] = meta["axis"]
            if code == 2:
                meta["mode"] = int(times[i])
        if code == 2:
            eig = getattr(arr, "eigns", None)
            if eig is not None and i < len(eig) and eig[i] >= 0:
                meta["frequency"] = math.sqrt(eig[i]) / (2 * math.pi)
        yield meta, data.astype(float, copy=False)


def peak(values):
    if not np.isfinite(values).any():
        raise ValueError("结果帧没有有限数值")
    return int(np.argmax(np.where(np.isfinite(values), values, -np.inf)))


def translation(meta, ids, data, node):
    uvw = data[:, :3]
    mag = np.linalg.norm(uvw, axis=1)
    i = peak(mag)
    row = dict(
        meta,
        max_translation=float(mag[i]),
        max_translation_node=int(ids[i]) if ids is not None else None,
        max_translation_xyz=uvw[i].tolist(),
    )
    if node is not None and ids is not None:
        hit = np.flatnonzero(ids == int(node))
        if len(hit) and np.isfinite(mag[hit[0]]):
            j = hit[0]
            row["node"] = dict(id=int(node), xyz=data[j].tolist(), translation=float(mag[j]))
    return row


def stress(meta, data, names, arr):
    columns = dict(zip(names, data.T))
    vm = next((s for s in ("von_mises", "vonmises", "von_mises_stress") if s in columns), None)
    indices = [
        i
        for i, n in enumerate(names)
        if n
        not in ("fiber_distance", "fiber_curvature", "angle", "fiber", "von_mises", "max_shear")
        and not n.startswith(("e", "strain", "eff_", "margin", "ms_", "location", "station"))
    ]
    if not names:
        indices = list(range(min(6, data.shape[1])))
    comp = np.abs(data[:, indices]) if indices else None
    if vm:
        values, kind = columns[vm], "column:" + vm
    elif {"oxx", "oyy", "txy"} <= columns.keys() and (
        {"ozz", "tyz", "txz"} <= columns.keys()
        or any(x in str(getattr(arr, "element_name", "")).upper() for x in ("QUAD", "TRIA"))
    ):
        x, y, z, xy, yz, xz = (
            columns.get(k, 0.0) for k in ("oxx", "oyy", "ozz", "txy", "tyz", "txz")
        )
        values = np.sqrt(
            0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) + 3 * (xy**2 + yz**2 + xz**2)
        )
        kind = "computed:von Mises" if "tyz" in columns else "computed:von Mises (shell, txz=tyz=0)"
    elif comp is not None:
        values, kind = np.nanmax(comp, axis=1), "max|component| (not von Mises)"
    else:
        raise ValueError("无可识别应力列")
    i = peak(values)
    en, e = getattr(arr, "element_node", None), getattr(arr, "element", None)
    eid = (
        int(en[i, 0])
        if en is not None
        else int(e[i])
        if e is not None and len(e) == len(data)
        else None
    )
    if (
        eid is None
        and e is not None
        and len(e) * 2 == len(data)
        and "fiber_distance" in names
        and "nonlinear" in str(getattr(arr, "element_name", "")).lower()
    ):
        eid = int(e[i // 2])
    return dict(
        meta,
        peak=float(values[i]),
        peak_kind=kind,
        peak_eid=eid,
        peak_node=int(en[i, 1]) if en is not None else None,
        max_abs_component=float(np.nanmax(comp if comp is not None else values)),
    )


def summarize(op2, node, grid_ids, stress_arrays):
    result = dict(displacements=[], modes=[], stresses=[], notes=[])
    for attr, label in [("displacements", "displacements"), ("eigenvectors", "modes")]:
        for key, arr in (getattr(op2, attr, None) or {}).items():
            try:
                ids = grid_ids(arr)
                history, maxima = [], np.zeros(6)
                for meta, data in frames(arr):
                    if data.shape[1] < 3:
                        raise ValueError("缺少平动分量")
                    history.append(translation(meta, ids, data, node))
                    n = min(data.shape[1], 6)
                    maxima[:n] = np.fmax(maxima[:n], np.nanmax(abs(data[:, :n]), axis=0))
                best = max(history, key=lambda r: r["max_translation"])
                row = dict(
                    best,
                    subcase=number(key),
                    table=str(getattr(arr, "table_name", "")),
                    ntimes=len(history),
                    n_nodes=len(data),
                    history=history,
                    max_abs_by_component=dict(
                        zip(("TX", "TY", "TZ", "RX", "RY", "RZ"), maxima.tolist())
                    ),
                )
                result[label].append(row)
            except Exception as exc:
                result["notes"].append("%s %s: %s" % (attr, key, exc))
    for name, key, arr in stress_arrays(op2):
        try:
            get = getattr(arr, "get_headers", None)
            names = [str(x).lower() for x in (get() if get else getattr(arr, "headers", []))]
            history = []
            for meta, data in frames(arr):
                history.append(stress(meta, data, names, arr))
            best = max(history, key=lambda r: r["peak"])
            result["stresses"].append(
                dict(
                    best,
                    name=name,
                    subcase=number(key),
                    element=str(getattr(arr, "element_name", "")),
                    table=str(getattr(arr, "table_name", "")),
                    n_rows=len(data),
                    n_components=data.shape[1],
                    headers=names,
                    ntimes=len(history),
                    history=history,
                    max_abs_component=max(r["max_abs_component"] for r in history),
                )
            )
        except Exception as exc:
            result["stresses"].append(dict(name=name, error=str(exc)[:200]))
    return result


def domains(f):
    from .nastran import DOMAINS_KEY

    index = {}
    for row in f[DOMAINS_KEY]:

        def val(k, default=0):
            return row[k].item() if k in row.dtype.names else default

        item = dict(domain=val("ID"), subcase=val("SUBCASE"), step=val("STEP"))
        if val("MODE"):
            item["mode"] = val("MODE")
            if val("ANALYSIS") == 2 and val("TIME_FREQ_EIGR", -1) >= 0:
                item["frequency"] = math.sqrt(val("TIME_FREQ_EIGR")) / (2 * math.pi)
        elif val("ANALYSIS") == 6:
            item["time"] = val("TIME_FREQ_EIGR")
        index[item["domain"]] = item
    return index


def slices(dataset):
    """Index even interleaved domains, without reading all vector fields into RAM."""
    offsets = {}
    for start in range(0, len(dataset), 131072):
        ids = dataset.fields("DOMAIN_ID")[start : start + 131072]
        cuts = np.r_[0, np.flatnonzero(ids[1:] != ids[:-1]) + 1, len(ids)]
        for a, b in zip(cuts, cuts[1:]):
            offsets.setdefault(int(ids[a]), []).append(slice(start + a, start + b))
    return offsets


def get_rows(dataset, spans):
    if len(spans) == 1:
        return dataset[spans[0]]
    return np.concatenate([dataset[s] for s in spans])


def read_h5(path, node=None):
    import h5py

    from .nastran import DISP_KEY, EIGENVECTOR_KEY

    out = dict(displacements=[], modes=[], stresses=[], notes=[], reader="HDF5")
    with h5py.File(str(path), "r") as f:
        index = domains(f)
        for key, kind in [(DISP_KEY, "displacements"), (EIGENVECTOR_KEY, "modes")]:
            if key not in f:
                continue
            groups = {}
            for domain, spans in slices(f[key]).items():
                rows = get_rows(f[key], spans)
                data = np.column_stack(
                    [rows[k] for k in ("X", "Y", "Z", "RX", "RY", "RZ") if k in rows.dtype.names]
                ).astype(float)
                meta = index[domain]
                history = groups.setdefault(meta["subcase"], [])
                history.append(
                    translation(dict(meta, frame=len(history) + 1), rows["ID"], data, node)
                )
            for sub, history in groups.items():
                out[kind].append(
                    dict(
                        max(history, key=lambda r: r["max_translation"]),
                        history=history,
                        ntimes=len(history),
                        subcase=sub,
                    )
                )
        for name, ds in f.get("NASTRAN/RESULT/ELEMENTAL/STRESS", {}).items():
            fields = set(ds.dtype.names or ()) if hasattr(ds, "dtype") else set()
            prefix = "S" if "SX1" in fields else ""
            if {"EID", "DOMAIN_ID"} - fields:
                out["notes"].append("HDF5 未提取应力表 " + name)
                continue
            if name == "BAR" and {"MAXA", "MAXB", "MINA", "MINB"} <= fields:
                label = "absolute end normal stress"
            elif name == "ROD" and "A" in fields:
                label = "absolute axial stress"
            elif (
                name in ("HEXA", "TETRA", "PENTA")
                and {"X", "Y", "Z", "TXY", "TZX", "TYZ"} <= fields
            ):
                label = "solid von Mises"
            elif ("QUAD" in name or "TRIA" in name) and {
                "TXY1",
                prefix + "X1",
                prefix + "Y1",
            } <= fields:
                label = "shell von Mises (txz=tyz=0)"
            else:
                out["notes"].append("HDF5 未提取应力表 " + name)
                continue
            groups = {}
            for domain, spans in slices(ds).items():
                rows = get_rows(ds, spans)
                if name == "BAR":
                    values = np.abs(
                        np.column_stack([rows[k] for k in ("MAXA", "MAXB", "MINA", "MINB")])
                    )
                elif name == "ROD":
                    values = np.abs(rows["A"])
                elif name in ("HEXA", "TETRA", "PENTA"):
                    x, y, z = (rows[k] for k in "XYZ")
                    shear = sum(rows[k] ** 2 for k in ("TXY", "TZX", "TYZ"))
                    values = np.sqrt(0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) + 3 * shear)
                else:
                    sides = []
                    for side in ("1", "2"):
                        if "TXY" + side not in fields:
                            continue
                        x, y = [rows[prefix + k + side] for k in "XY"]
                        z = rows[prefix + "Z" + side] if prefix + "Z" + side in fields else 0.0
                        sides.append(
                            np.sqrt(
                                0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2)
                                + 3 * rows["TXY" + side] ** 2
                            )
                        )
                    values = np.column_stack(sides)
                j = peak(values.ravel())
                v = float(values.flat[j])
                e = int(rows["EID"][np.unravel_index(j, values.shape)[0]])
                meta = index[domain]
                history = groups.setdefault(meta["subcase"], [])
                history.append(
                    dict(
                        meta,
                        frame=len(history) + 1,
                        peak=v,
                        peak_eid=e,
                        peak_kind=label,
                    )
                )
            for sub, history in groups.items():
                out["stresses"].append(
                    dict(
                        max(history, key=lambda r: r["peak"]),
                        name=name,
                        history=history,
                        subcase=sub,
                        ntimes=len(history),
                    )
                )
    return out
