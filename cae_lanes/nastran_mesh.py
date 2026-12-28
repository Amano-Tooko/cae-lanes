"""Parametric meshes and typed mixed-element assemblies in consistent units."""

import math

from .nastran_bdf import _free_field_card
from .nastran_create import integer, positive, real


def block(length, width, height, nx, ny, nz, element="CHEXA"):
    dims = list(map(positive, (length, width, height)))
    div = list(map(integer, (nx, ny, nz)))
    if (
        math.prod(n + 1 for n in div) > 1_000_000
        or nx * ny * nz * {"CHEXA": 1, "CTETRA": 6, "CPENTA": 2}[element] > 1000000
    ):
        raise ValueError("Mesh exceeds one million nodes or elements")
    s, t = nx + 1, (nx + 1) * (ny + 1)
    nodes, cells, fixed = [], [], []
    for k in range(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                a = len(nodes) + 1
                nodes.append([a, *(x * d / n for x, d, n in zip((i, j, k), dims, div))])
                if not i:
                    fixed.append(a)
                if i == nx or j == ny or k == nz:
                    continue
                b, c, d = a + 1, a + s + 1, a + s
                e, f, g, h = a + t, b + t, c + t, d + t
                parts = [(a, b, c, d, e, f, g, h)]
                if element == "CPENTA":
                    parts = [(a, b, c, e, f, g), (a, c, d, e, g, h)]
                elif element == "CTETRA":
                    ring = [b, c, d, h, e, f, b]
                    parts = [(a, u, v, g) for u, v in zip(ring, ring[1:])]
                for ids in parts:
                    cells.append([element, len(cells) + 1, 1, *ids])
    return nodes, cells, [[123, *fixed]]


def line(length, n):
    if integer(n) >= 1000000:
        raise ValueError("Too many segments")
    return [[i + 1, positive(length) * i / n, 0, 0] for i in range(n + 1)]


def parametric(model):
    if set(model) == {"assembly"}:
        return model["assembly"]
    if set(model) == {"oscillator"}:
        p = model["oscillator"]
        if set(p) - {"mass", "k", "c"}:
            raise ValueError("Expected mass, k and optional c")
        cells = [["CONM2", 1, 1, p["mass"]], ["CELAS2", 2, p["k"], 1, 1, 0, 0]]
        if "c" in p:
            cells.append(["CDAMP2", 3, p["c"], 1, 1, 0, 0])
        return dict(nodes=[[1, 0, 0, 0]], elements=cells, constraints=[[23456, 1]])
    (kind,) = set(model) - {"material"}
    p, mat = model[kind], model["material"]
    if set(mat) != {"E", "nu", "rho"}:
        raise ValueError("Expected E, nu, rho")
    if kind == "solid":
        nodes, cells, bc = block(**p)
        prop = ["PSOLID", 1, 1]
    else:
        rod = kind == "rod"
        if kind not in ("beam", "rod") or set(p) != (
            {"length", "n", "area"} if rod else {"length", "n", "width", "height"}
        ):
            raise ValueError("Invalid beam or rod parameters")
        nodes = line(p["length"], p["n"])
        bc = [[123456, 1]]
        if rod:
            prop = ["PROD", 1, 1, p["area"]]
            bc.append([23456, *range(2, len(nodes) + 1)])
        else:
            prop = ["PBAR", 1, 1, p["width"], p["height"]]
        cells = [
            ["CROD" if rod else "CBAR", i, 1, i, i + 1, *([] if rod else [0, 0, 1])]
            for i in range(1, len(nodes))
        ]
    return dict(
        nodes=nodes,
        elements=cells,
        constraints=bc,
        materials=[[1, mat["E"], mat["nu"], mat["rho"]]],
        properties=[prop],
    )


def assembly(nodes, elements, constraints, materials=(), properties=()):
    lines = ["SOL 103", "CEND", "SPC = 2", "BEGIN BULK"]
    xyz, mids, props, eids, used, locked = {}, set(), {}, set(), set(), set()

    def emit(card, *fields):
        lines.extend(_free_field_card(card, list(map(str, fields))))

    def unique(i, ids):
        if integer(i) in ids:
            raise ValueError(f"Duplicate ID {i}")

    for i, x, y, z in nodes:
        unique(i, xyz)
        point = list(map(real, (x, y, z)))
        xyz[i] = tuple(map(float, point))
        emit("GRID", i, "", *point)
    for i, e, nu, rho in materials:
        unique(i, mids)
        mids.add(i)
        if not -1 < float(real(nu)) < 0.5:
            raise ValueError("Invalid Poisson ratio")
        emit("MAT1", i, real(positive(e)), "", real(nu), real(positive(rho)))
    for card, i, m, *params in properties:
        unique(i, props)
        if (
            integer(m) not in mids
            or len(params) != {"PBAR": 2, "PROD": 1, "PSHELL": 1, "PSOLID": 0}[card]
        ):
            raise ValueError("Invalid material reference or section")
        props[i] = card
        data = [real(positive(v)) for v in params]
        if card == "PBAR":
            b, h = params
            u, v = sorted(params)
            # Saint-Venant approximation for a rectangular cross-section.
            j = v * u**3 * (1 / 3 - 0.21 * u / v * (1 - (u / v) ** 4 / 12))
            data = [
                *map(real, (b * h, b * h**3 / 12, h * b**3 / 12, j)),
                "",
                "",
                *map(real, (h / 2, b / 2, h / 2, -b / 2, -h / 2, -b / 2, -h / 2, b / 2)),
            ]
        elif card == "PSHELL":
            data.extend([m, "", m])
        emit(card, i, m, *data)

    specs = {
        "CBAR": ("PBAR", 2),
        "CROD": ("PROD", 2),
        "CTRIA3": ("PSHELL", 3),
        "CQUAD4": ("PSHELL", 4),
        "CHEXA": ("PSOLID", 8),
        "CPENTA": ("PSOLID", 6),
        "CTETRA": ("PSOLID", 4),
    }
    for card, i, *args in elements:
        unique(i, eids)
        eids.add(i)
        if card in ("CELAS2", "CDAMP2"):
            k, a, c, b, d = args
            ground = type(b) is int and b == 0
            if (
                integer(c) > 6
                or (ground and (type(d) is not int or d != 0))
                or (not ground and integer(d) > 6)
            ):
                raise ValueError("Invalid connector DOFs, use 0,0 for ground")
            ids = [a, b] if b else [a]
            emit(card, i, real(positive(k)), a, c, b or "", d or "")
        elif card == "CONM2":
            a, mass = args
            ids = [a]
            emit(card, i, a, 0, real(positive(mass)))
        else:
            pid, *rest = args
            prop, count = specs[card]
            ids, vec = rest[:count], rest[count:]
            if (
                props.get(integer(pid)) != prop
                or len(ids) != count
                or len(vec) != (3 if card == "CBAR" else 0)
            ):
                raise ValueError(f"Invalid connectivity or property for {card}")
            emit(card, i, pid, *ids, *map(real, vec))
        points = [xyz[integer(n)] for n in ids]
        if len(set(ids)) != len(ids) or (card in specs and len(set(points)) != len(ids)):
            raise ValueError(f"Repeated node in element {i}")
        if card == "CBAR":
            axis = [y - x for x, y in zip(*points)]
            if all(axis[j - 1] * vec[j - 2] == axis[j - 2] * vec[j - 1] for j in range(3)):
                raise ValueError("CBAR orientation parallel to axis")
        used.update(ids)
    if not used or used != xyz.keys() or not constraints:
        raise ValueError("Check unused nodes or missing constraints")
    for dofs, *ids in constraints:
        digits = str(integer(dofs))
        if not ids or digits != "".join(sorted(set(digits))) or set(digits) - set("123456"):
            raise ValueError("Invalid SPC1 components")
        for n in ids:
            for d in map(int, digits):
                if integer(n) not in xyz or (n, d) in locked:
                    raise ValueError("Unknown or duplicate constrained DOF")
                locked.add((n, d))
        emit("SPC1", 2, dofs, *ids)
    return lines, xyz, locked
