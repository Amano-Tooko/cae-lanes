"""Nastran deck parsing, SOL 103 / SOL 400 conversion and mesh extraction."""

from __future__ import annotations

import math
import re
from pathlib import Path

CONTACT_BULK_CARDS = {
    "BCBODY1",
    "BCBODY",
    "BCONP",
    "BCPARA",
    "BCTABLE",
    "BCTSET",
    "BCONPRG",
    "BCONECT",
}


def card_name(line: str) -> str:
    """Read a card name from free, small fixed, or large-field input."""
    body = line.split("$", 1)[0]
    if not body.strip():
        return ""
    name = body.split(",", 1)[0].strip() if "," in body else body[:8].strip()
    return name.upper().rstrip("*")


def card_fields(line: str) -> list[str]:
    """Decode one physical row. Columns 73-80 hold a continuation label."""
    body = line.split("$", 1)[0].rstrip()
    if "," in body:
        fields = [v.strip() for v in body.split(",")]
        slots = 4 if fields[0].endswith("*") or fields[0].startswith("*") else 8
        if len(fields) == slots + 2 and re.fullmatch(r"[+*][A-Za-z0-9_]*", fields[-1]):
            fields.pop()
        return fields
    head = body[:8].strip()
    width = 16 if head.endswith("*") or head.startswith("*") else 8
    body = body[:72]
    return [head] + [body[i:i+width].strip() for i in range(8, len(body), width)]


def is_continuation(line: str) -> bool:
    body = line.split("$", 1)[0]
    return body.lstrip().startswith(("+", "*", ",")) or (
        bool(body.strip()) and not body[:8].strip()
    )


def split_model(text: str) -> tuple[list[str], list[str]]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^\s*BEGIN[\s,]+BULK\b", line, re.I):
            return lines[:i], lines[i + 1 :]
    raise ValueError("未找到 BEGIN BULK，当前工具只支持标准 Nastran BDF。")


def case_control_sid(lines: list[str], keyword: str) -> int | None:
    """Return the first numeric SID referenced by a source Case Control line."""
    pattern = rf"^\s*{re.escape(keyword)}\s*=\s*(\d+)\b"
    for line in lines:
        match = re.match(pattern, line.split("$", 1)[0], re.I)
        if match:
            return int(match.group(1))
    return None


def next_sid(lines: list[str]) -> int:
    values: list[int] = []
    for line in lines:
        for token in re.findall(r"(?<![.\d-])\d{1,8}(?![.\d])", line.split("$", 1)[0]):
            values.append(int(token))
    return max(900000, (max(values, default=0) // 100 + 1) * 100)


def tabled1_real(value: float) -> str:
    """Format one TABLED1 value for an eight-column MSC free-field slot."""
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("TABLED1 数值必须是有限实数。")
    if value == 0.0:
        return "0."
    for precision in range(7, 0, -1):
        text = "%.*g" % (precision, value)
        if "e" not in text.lower() and "." not in text:
            text += "."
        if len(text) <= 8:
            return text
    raise ValueError("TABLED1 数值无法压缩到 8 列：%s" % value)


def tabled1(sid: int, points: list[tuple[float, float]]) -> list[str]:
    """Write a solver-safe free-field TABLED1.

    Continuations start with a blank first free-field slot (a leading comma).
    Each non-final continuation contains exactly four X/Y pairs: MSC Nastran
    treats omitted slots on an intermediate TABLED1 continuation as invalid
    NULL tuples. Values are limited to eight columns so a full continuation
    is at most 72 columns (comma + eight fields + seven separators).
    """
    fields: list[str] = []
    for x, y in points:
        fields.extend((tabled1_real(x), tabled1_real(y)))

    rows = [f"TABLED1,{sid}"]
    for index in range(0, len(fields), 8):
        chunk = fields[index : index + 8]
        final_chunk = index + 8 >= len(fields)
        row = "," + ",".join(chunk)
        if final_chunk and len(row + ",ENDT") <= 72:
            rows.append(row + ",ENDT")
        else:
            rows.append(row)
            if final_chunk:
                rows.append(",ENDT")
    return rows


def nas_real(value: float) -> str:
    """MSC's strict reader distinguishes integer and real fields on some cards."""
    text = f"{value:g}"
    return text if any(marker in text.upper() for marker in (".", "E")) else text + "."


def parse_points(value: str, final_time: float) -> list[tuple[float, float]]:
    if not value.strip():
        return [(0.0, 0.0), (final_time * 0.2, 1.0), (final_time, 1.0)]
    points = []
    for pair in value.replace(";", "\n").splitlines():
        bits = [x.strip() for x in pair.split(",")]
        if len(bits) != 2:
            raise ValueError("时间表格式应为：时间,系数；时间,系数")
        points.append((float(bits[0]), float(bits[1])))
    if len(points) < 2 or any(points[i][0] >= points[i + 1][0] for i in range(len(points) - 1)):
        raise ValueError("时间表至少两点，且时间必须严格递增。")
    return points


def nastran_number(value: str) -> float:
    """Read ordinary and compact Nastran real values such as 1.1+8."""
    text = value.strip().upper().replace("D", "E")
    try:
        return float(text)
    except ValueError:
        match = re.fullmatch(r"([+-]?(?:\d*\.\d+|\d+\.))(?:([+-]\d+))", text)
        if match:
            return float(match.group(1) + "E" + match.group(2))
        raise ValueError("无法读取数值：" + value)


def is_lgdisp(line: str) -> bool:
    fields = [x.strip().upper() for x in card_fields(line)]
    return len(fields) >= 2 and fields[0] == "PARAM" and fields[1] == "LGDISP"


OUTPUT_CONTROL_OPTIONS = (
    ("displacement", "位移", "DISPLACEMENT", "node"),
    ("stress", "应力", "STRESS", "element"),
    ("acceleration", "加速度", "ACCELERATION", "node"),
    ("force", "单元力", "FORCE", "element"),
    ("mpcforce", "MPC力", "MPCFORCE", "node"),
)


OUTPUT_CONTROL_KINDS = {"node": "节点", "element": "单元"}


OUTPUT_SET_BASE = 9001


SET_VALUES_PER_LINE = 8


CASE_CONTROL_LINE_LIMIT = 72


def _set_value_tokens(ids):
    """Compress ascending ids into ``a THRU b`` tokens for a Case Control SET."""
    tokens = []
    start = previous = None
    for value in ids:
        if start is None:
            start = previous = value
        elif value == previous + 1:
            previous = value
        else:
            tokens.append(str(start) if start == previous else "%d THRU %d" % (start, previous))
            start = previous = value
    if start is not None:
        tokens.append(str(start) if start == previous else "%d THRU %d" % (start, previous))
    return tokens


def _set_command_lines(sid, ids, values_per_line=SET_VALUES_PER_LINE):
    """Return one possibly continued Case Control ``SET`` command.

    MSC Nastran continues a SET command when the physical line ends with a
    comma.  Continuation lines therefore contain only more values, rather than
    repeating ``SET sid =`` (which would redefine the set).  Keep every line
    within the 72-column Case Control limit and never split ``a THRU b``.
    """
    tokens = _set_value_tokens(sorted({int(value) for value in ids}))
    if not tokens:
        return []
    first_prefix = "SET %s = " % sid
    continuation_prefix = " " * len(first_prefix)
    lines = []
    current = first_prefix
    count = 0
    for token in tokens:
        separator = "" if current.rstrip().endswith("=") else ", "
        candidate = current + separator + token
        if count and (count >= values_per_line or len(candidate) + 1 > CASE_CONTROL_LINE_LIMIT):
            lines.append(current + ",")
            current = continuation_prefix + token
            count = 1
        else:
            current = candidate
            count += 1
    lines.append(current)
    return lines


def output_control_requests(requests, selection, allocate):
    """Build the post-processing Case Control requests and their SET commands.

    ``requests`` maps an option key to ``"none"``, ``"all"`` or ``"partial"``.
    ``selection`` maps an option key to the ids chosen for it in the viewer.
    Each option is chosen on its own, so a SET is shared only when two options
    really list the same ids.  Returns ``(set_lines, case_lines, summary)``.
    The SET lines belong directly after CEND so they precede the subcase that
    references them.
    """
    set_ids = {}
    set_lines = []
    case_lines = []
    summary = []
    for key, label, card, kind in OUTPUT_CONTROL_OPTIONS:
        mode = str(requests.get(key, "none") or "none").strip().lower()
        if mode not in {"none", "all", "partial"}:
            raise ValueError("后处理输出：%s 的范围设置无效。" % label)
        if mode == "none":
            continue
        if mode == "all":
            variant = ",VONMISES,BILIN" if card == "STRESS" else ""
            case_lines.append("  %s(PLOT,SORT1,REAL%s) = ALL" % (card, variant))
            summary.append("%s=全部模型" % label)
            continue
        ids = sorted({int(value) for value in selection.get(key, [])})
        if not ids:
            raise ValueError(
                "后处理输出：%s 选择了部分模型，但没有为它选定%s；请在模型查看器"
                "的“后处理输出”菜单中选择“部分模型”，选好后点击“完成”。"
                % (label, OUTPUT_CONTROL_KINDS[kind])
            )
        group = (kind, tuple(ids))
        if group not in set_ids:
            set_ids[group] = allocate()
            set_lines.extend(_set_command_lines(set_ids[group], ids))
        case_lines.append("  %s(PLOT,SORT1,REAL) = %s" % (card, set_ids[group]))
        summary.append(
            "%s=SET %s（部分模型，%s个%s）"
            % (label, set_ids[group], len(ids), OUTPUT_CONTROL_KINDS[kind])
        )
    return set_lines, case_lines, summary


def _output_control_settings(settings):
    """Return ``(requests, selection)`` for the post-processing output control.

    Callers that predate the GUI control pass nothing, so they keep the requests
    this program has always written: displacement and acceleration of the whole
    model.  A caller that means "write none" says so explicitly.
    """
    requests = settings.get("output_requests")
    if not requests:
        requests = {"displacement": "all", "acceleration": "all"}
    return requests, settings.get("output_selection") or {}


def output_set_allocator(case_lines, bulk_lines):
    """Allocate Case Control SET ids that no source SET or SET1 already uses."""
    used = set()
    for line in case_lines:
        match = re.match(r"\s*SET\s+(\d+)\s*=", line, re.I)
        if match:
            used.add(int(match.group(1)))
    for block in _card_blocks(bulk_lines):
        if card_name(block[0]) != "SET1":
            continue
        fields = _block_data_fields(block)
        if fields and re.fullmatch(r"\d+", fields[0] or ""):
            used.add(int(fields[0]))
    candidate = OUTPUT_SET_BASE

    def allocate():
        nonlocal candidate
        while candidate in used:
            candidate += 1
        if candidate > 99999999:
            raise ValueError("没有可用的后处理输出 SET 编号。")
        value = candidate
        used.add(value)
        candidate += 1
        return value

    return allocate


PARK_PREFIX = "$BDFCONV-DYNAMIC$"


DYNAMIC_ONLY_CARDS = {
    "DLOAD",
    "TLOAD1",
    "TLOAD2",
    "RLOAD1",
    "RLOAD2",
    "DAREA",
    "LSEQ",
    "TABLED1",
    "TABLED2",
    "TABLED3",
    "TABLED4",
    "DELAY",
    "DPHASE",
    "NLSTEP",
    "TSTEPNL",
    "NLMOPTS",
    "NOLIN1",
    "NOLIN2",
    "NOLIN3",
    "NOLIN4",
    "GRAV",
    "FORCE",
    "FORCE1",
    "FORCE2",
    "MOMENT",
    "MOMENT1",
    "MOMENT2",
    "SPCD",
    "PLOAD",
    "PLOAD1",
    "PLOAD2",
    "PLOAD4",
    "RFORCE",
    "TEMP",
    "LOAD",
}


WIND_UNIT_FACTORS = {
    "PRESSURE": {"Pa": 1.0, "kPa": 1.0e3, "MPa": 1.0e6},
    "FORCE": {"N": 1.0, "kN": 1.0e3},
}


def wind_unit_factor(quantity, unit=""):
    """Validate a wind curve unit and return its SI conversion factor."""
    quantity = str(quantity or "PRESSURE").strip().upper()
    if quantity not in WIND_UNIT_FACTORS:
        raise ValueError("风阻大小类型必须为 PRESSURE（壳单元压力）或 FORCE（单元/节点总力）。")
    unit = str(unit or ("Pa" if quantity == "PRESSURE" else "N")).strip()
    aliases = {name.lower(): name for name in WIND_UNIT_FACTORS[quantity]}
    canonical = aliases.get(unit.lower())
    if canonical is None:
        raise ValueError(
            "%s 类型的曲线单位必须是：%s。" % (quantity, "/".join(WIND_UNIT_FACTORS[quantity]))
        )
    return canonical, WIND_UNIT_FACTORS[quantity][canonical]


def _card_blocks(lines):
    """Yield complete Bulk Data card blocks without rewriting their contents."""
    block = []
    for line in lines:
        if block and not is_continuation(line) and card_name(line):
            yield block
            block = []
        block.append(line)
    if block:
        yield block


PURE_MODAL_REMOVE_CARDS = (
    set(DYNAMIC_ONLY_CARDS)
    | {"EIGR", "EIGRL", "EIGC", "PBARN1", "PSHLN1", "PSLDN1", "NLPARM", "NLPCI"}
    | set(CONTACT_BULK_CARDS)
)


def _pure_modal_bulk(lines):
    """Return only structural/linear Bulk Data suitable for a plain SOL 103.

    Full-line comments and legacy parked payload are deliberately discarded so
    the result does not carry a hidden copy of the dynamic model.  Older modal
    files containing PARK_PREFIX remain readable by _restore_dynamic_bulk when
    they are converted in the other direction.
    """
    clean = [line for line in lines if line.strip() and not line.lstrip().startswith("$")]
    result = []
    for block in _card_blocks(clean):
        first = block[0]
        if card_name(first) in PURE_MODAL_REMOVE_CARDS or is_lgdisp(first):
            continue
        result.extend(block)
    return result


def _restore_dynamic_bulk(lines):
    return [line[len(PARK_PREFIX) :] if line.startswith(PARK_PREFIX) else line for line in lines]


def _remove_cards(lines, names):
    result = []
    for block in _card_blocks(lines):
        if card_name(block[0]) not in names:
            result.extend(block)
    return result


def _remove_cards_with_ids(lines, names, ids):
    result = []
    for block in _card_blocks(lines):
        first = block[0]
        if card_name(first) in names and _card_primary_id(first) in ids:
            continue
        result.extend(block)
    return result


PHYSICAL_DYNAMIC_CARDS = {
    "DLOAD",
    "TLOAD1",
    "TLOAD2",
    "RLOAD1",
    "RLOAD2",
    "DAREA",
    "LSEQ",
    "NLSTEP",
    "TSTEPNL",
    "GRAV",
    "FORCE",
    "FORCE1",
    "FORCE2",
    "MOMENT",
    "SPCD",
    "MOMENT1",
    "MOMENT2",
    "PLOAD",
    "PLOAD1",
    "PLOAD2",
    "PLOAD4",
    "RFORCE",
    "TEMP",
    "LOAD",
}


def _all_integer_tokens(lines):
    """Return positive integer tokens outside comments for global-safe IDs."""
    used = set()
    for line in lines:
        for token in re.findall(r"(?<![.\d-])\d{1,8}(?![.\d])", line.split("$", 1)[0]):
            value = int(token)
            if value > 0:
                used.add(value)
    return used


def _sid_allocator(lines, compact_ids=False):
    if compact_ids:
        # Start with four-digit IDs for readability, but avoid every integer
        # already present anywhere in Bulk Data, not merely same-card SIDs.
        # This is deliberately stricter than Nastran's separate namespaces.
        used = _all_integer_tokens(lines)
        candidate = 1000
    else:
        used = {_card_primary_id(line) for line in lines}
        used.discard(None)
        candidate = next_sid(lines)

    def allocate():
        nonlocal candidate
        while candidate in used:
            candidate += 1
        if candidate > 99999999:
            raise ValueError("没有可用的8位自动编号。")
        value = candidate
        used.add(value)
        candidate += 1
        return value

    return allocate


def _dload_card(sid, tload_ids):
    fields = []
    for tload_sid in tload_ids:
        fields.extend(["1.", str(tload_sid)])
    rows = ["DLOAD,%s,1.,%s" % (sid, ",".join(fields[:6]))]
    for index in range(6, len(fields), 8):
        rows.append("+," + ",".join(fields[index : index + 8]))
    return rows


def build_physical_dynamic_cards(existing_bulk, loads, duration, dt, compact_ids=False):
    """Build a complete transient load chain from user-facing physical data."""
    duration = float(duration)
    dt = float(dt)
    if duration <= 0 or dt <= 0:
        raise ValueError("总时间和时间步长必须大于0。")
    increments_float = duration / dt
    increments = int(round(increments_float))
    if increments < 1 or abs(increments_float - increments) > 1e-7:
        raise ValueError("总时间必须能够被时间步长整除。")
    if not loads:
        raise ValueError("请至少添加一个重力、力、力矩、压力或运动输入。")

    geometry_grids, geometry_elements, _frames = _wind_geometry_inventory(existing_bulk)

    allocate = _sid_allocator(existing_bulk, compact_ids)
    loadset_sid, dload_sid, nlstep_sid = allocate(), allocate(), allocate()
    cards = []
    tload_ids = []
    summary = []
    for index, load in enumerate(loads, 1):
        kind = str(load.get("type", "")).strip().upper()
        if kind not in {"FORCE", "MOMENT", "GRAV", "PRESSURE", "DISPLACEMENT", "VELOCITY"}:
            raise ValueError("第%s个载荷类型无效。" % index)
        magnitude = float(load.get("magnitude", ""))
        load_sid, excite_sid, table_sid, tload_sid = (
            allocate(),
            allocate(),
            allocate(),
            allocate(),
        )
        if kind == "PRESSURE":
            eids = parse_wind_elements(load.get("elements", ""))
            missing = [eid for eid in eids if eid not in geometry_elements]
            if missing:
                raise ValueError(
                    "第%s个压力载荷的壳单元不存在：%s" % (index, ",".join(map(str, missing[:12])))
                )
            mode = str(load.get("direction_mode", "NORMAL")).upper()
            reverse = str(load.get("side", "NORMAL")).upper() == "REVERSE"
            fixed = [float(load.get(axis, "0")) for axis in ("x", "y", "z")]
            fixed_norm = sum(value * value for value in fixed) ** 0.5
            if mode == "FIXED" and fixed_norm <= 0:
                raise ValueError("第%s个压力载荷的固定方向向量不能为零。" % index)
            if fixed_norm > 0:
                fixed = [value / fixed_norm for value in fixed]
                if reverse:
                    fixed = [-value for value in fixed]
            corner_values = load.get("pressures")
            for eid in eids:
                if mode == "FIXED":
                    direction = fixed
                else:
                    _area, normal = _element_area_normal(
                        eid, geometry_elements[eid], geometry_grids
                    )
                    sign = -1.0 if reverse else 1.0
                    direction = [sign * value for value in normal]
                if corner_values:
                    pressures = [float(value) for value in corner_values]
                else:
                    pressures = [magnitude]
                while len(pressures) < 4:
                    pressures.append(pressures[-1])
                fields = [str(load_sid), str(eid)]
                fields.extend(nas_real(value) for value in pressures[:4])
                cid_text = str(load.get("cid", "0") or "0").strip()
                if not re.fullmatch(r"\d+", cid_text):
                    raise ValueError("第%s个压力载荷的坐标系必须为非负整数。" % index)
                fields.extend(["", "", cid_text])
                fields.extend(nas_real(value) for value in direction)
                fields.extend(["SURF", "NORM"])
                cards.extend(_free_field_card("PLOAD4", fields))
            location = "EID %s" % ",".join(map(str, eids))
        elif kind not in {"DISPLACEMENT", "VELOCITY"}:
            direction = [float(load.get(axis, "")) for axis in ("x", "y", "z")]
            norm = sum(value * value for value in direction) ** 0.5
            if norm <= 0:
                raise ValueError("第%s个载荷的方向向量不能为零。" % index)
            direction = [value / norm for value in direction]
        if kind == "GRAV":
            cid_text = str(load.get("cid", "0") or "0").strip()
            if not re.fullmatch(r"\d+", cid_text):
                raise ValueError("第%s个载荷的坐标系必须为非负整数。" % index)
            cid = int(cid_text)
            cards.append(
                "GRAV,{sid},{cid},{mag},{x},{y},{z}".format(
                    sid=load_sid,
                    cid=cid,
                    mag=nas_real(magnitude),
                    x=nas_real(direction[0]),
                    y=nas_real(direction[1]),
                    z=nas_real(direction[2]),
                )
            )
            location = "全模型"
        elif kind in {"FORCE", "MOMENT"}:
            grid = _positive_int(load.get("grid", ""), "第%s个载荷的节点" % index)
            if not any(
                card_name(line) == "GRID" and _card_primary_id(line) == grid
                for line in existing_bulk
            ):
                raise ValueError("第%s个载荷的节点 GRID %s 在模型中不存在。" % (index, grid))
            cid_text = str(load.get("cid", "0") or "0").strip()
            if not re.fullmatch(r"\d+", cid_text):
                raise ValueError("第%s个载荷的坐标系必须为非负整数。" % index)
            cid = int(cid_text)
            cards.append(
                "{kind},{sid},{grid},{cid},{mag},{x},{y},{z}".format(
                    kind=kind,
                    sid=load_sid,
                    grid=grid,
                    cid=cid,
                    mag=nas_real(magnitude),
                    x=nas_real(direction[0]),
                    y=nas_real(direction[1]),
                    z=nas_real(direction[2]),
                )
            )
            location = "GRID %s" % grid
        elif kind in {"DISPLACEMENT", "VELOCITY"}:
            grid = _positive_int(load.get("grid", ""), "第%s个运动输入的节点" % index)
            if grid not in geometry_grids:
                raise ValueError("第%s个运动输入的节点 GRID %s 在模型中不存在。" % (index, grid))
            component_text = str(load.get("component", "")).strip()
            if component_text not in set("123456") or len(component_text) != 1:
                raise ValueError("第%s个运动输入的分量必须是1～6中的一个。" % index)
            # SPCD D is the spatial amplitude; TABLED1 supplies the time
            # multiplier. The GRID displacement coordinate system (CD)
            # determines the component direction.
            cards.append("SPCD,%s,%s,%s,%s" % (load_sid, grid, component_text, nas_real(magnitude)))
            location = "GRID %s / 分量%s" % (grid, component_text)
        points = parse_points(str(load.get("curve", "")), duration)
        if points[0][0] < 0 or points[-1][0] > duration + 1e-12:
            raise ValueError("第%s个载荷的时间点必须位于0到总时间之间。" % index)
        if points[-1][0] < duration:
            points.append((duration, points[-1][1]))
        cards.extend(tabled1(table_sid, points))
        if kind in {"DISPLACEMENT", "VELOCITY"}:
            motion_type = "DISP" if kind == "DISPLACEMENT" else "VELO"
            cards.append("TLOAD1,%s,%s,,%s,%s" % (tload_sid, excite_sid, motion_type, table_sid))
        else:
            cards.append("TLOAD1,%s,%s,,,%s" % (tload_sid, excite_sid, table_sid))
        cards.append("LSEQ,%s,%s,%s" % (loadset_sid, excite_sid, load_sid))
        tload_ids.append(tload_sid)
        summary.append("%s(%s)" % (kind, location))
    cards.extend(_dload_card(dload_sid, tload_ids))
    cards.extend(
        [
            "NLSTEP,{sid},{duration}".format(sid=nlstep_sid, duration=nas_real(duration)),
            "+,GENERAL,25,,5",
            "+,FIXED,%s" % increments,
            "+,MECH,UPW,,.01",
        ]
    )
    return cards, {
        "loadset": loadset_sid,
        "dload": dload_sid,
        "nlstep": nlstep_sid,
        "increments": increments,
        "summary": summary,
    }


def _card_data_fields(line):
    return card_fields(line)[1:]


def parse_wind_elements(value):
    """Read element IDs such as ``123, 125 130-132``."""
    result = []
    for token in re.split(r"[\s,;，；]+", str(value).strip()):
        if not token:
            continue
        match = re.fullmatch(r"(\d+)\s*(?:-|:|THRU)\s*(\d+)", token, re.I)
        if match:
            first, last = map(int, match.groups())
            if first <= 0 or last < first:
                raise ValueError("风阻单元范围无效：" + token)
            result.extend(range(first, last + 1))
        elif re.fullmatch(r"\d+", token) and int(token) > 0:
            result.append(int(token))
        else:
            raise ValueError("风阻单元编号格式无效：" + token)
    if not result:
        raise ValueError("请至少填写一个受风单元 EID。")
    if len(set(result)) != len(result):
        raise ValueError("受风单元列表中存在重复 EID。")
    return result


def parse_element_ids(value, label="CBUSH单元"):
    """Read a compact positive element-id list without wind-specific wording."""
    result = []
    for token in re.split(r"[\s,;，；]+", str(value).strip()):
        if not token:
            continue
        match = re.fullmatch(r"(\d+)\s*(?:-|:|THRU)\s*(\d+)", token, re.I)
        if match:
            first, last = map(int, match.groups())
            if first <= 0 or last < first:
                raise ValueError("%s范围无效：%s" % (label, token))
            result.extend(range(first, last + 1))
        elif re.fullmatch(r"\d+", token) and int(token) > 0:
            result.append(int(token))
        else:
            raise ValueError("%s编号格式无效：%s" % (label, token))
    if not result:
        raise ValueError("请至少填写一个%s编号。" % label)
    if len(set(result)) != len(result):
        raise ValueError("%s列表中存在重复编号。" % label)
    return result


def parse_wind_curve(value):
    """Read angle/magnitude pairs, including ``0° 0 13° 0.1``."""
    cleaned = str(value).replace("°", " ").replace("，", " ").replace("；", " ")
    numbers = re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?", cleaned)
    if len(numbers) < 4 or len(numbers) % 2:
        raise ValueError("角度—风阻曲线至少需要两组完整数据，例如：0,0;13,0.1;16,0.8;20,2.0。")
    values = [float(number.replace("D", "E").replace("d", "e")) for number in numbers]
    points = list(zip(values[::2], values[1::2]))
    if any(points[index][0] >= points[index + 1][0] for index in range(len(points) - 1)):
        raise ValueError("风阻曲线角度必须严格递增。")
    if any(magnitude < 0 for _angle, magnitude in points):
        raise ValueError("风阻大小不能为负；请用 SPOS/SNEG 或方向向量控制方向。")
    return points


def _block_data_fields(block):
    """Retain omitted internal fields without treating labels as data."""
    values = []
    rows = [s.split("$", 1)[0] for s in block if s.split("$", 1)[0].strip()]
    for i, row in enumerate(rows):
        head, *data = card_fields(row)
        if i + 1 < len(rows):
            slots = 4 if head.endswith("*") or head.startswith("*") else 8
            if "," in row and len(data) == slots + 1 and not data[-1]:
                data.pop()
            data.extend([""] * (slots - len(data)))
        values.extend(data)
    while values and not values[-1]:
        values.pop()
    return values


def _align_grid_displacement_coordinates(lines, requests):
    """Apply consistent ``(GRID, CID, purpose)`` displacement-frame requests."""
    requested = {}
    purposes = {}
    for grid, coordinate_id, purpose in requests:
        if grid in requested and requested[grid] != coordinate_id:
            raise ValueError(
                "GRID %s 的坐标系设置冲突：%s 使用 CID %s，%s 使用 CID %s。"
                % (grid, purposes[grid], requested[grid], purpose, coordinate_id)
            )
        requested[grid] = coordinate_id
        purposes[grid] = purpose
    if not requested:
        return list(lines), []

    frames, _unsupported = rectangular_coordinate_frames(lines)
    missing_coordinates = sorted(set(requested.values()) - set(frames))
    if missing_coordinates:
        raise ValueError(
            "响应节点坐标系不存在或不是可用的 CORD2R：%s。"
            % ",".join(map(str, missing_coordinates))
        )
    result = []
    found = set()
    changes = []
    for block in _card_blocks(lines):
        if card_name(block[0]) != "GRID":
            result.extend(block)
            continue
        fields = _block_data_fields(block)
        if not fields or not re.fullmatch(r"\d+", fields[0] or ""):
            result.extend(block)
            continue
        grid = int(fields[0])
        if grid not in requested:
            result.extend(block)
            continue
        while len(fields) < 8:
            fields.append("")
        old_cd = int(fields[5]) if fields[5] else 0
        new_cd = requested[grid]
        found.add(grid)
        if old_cd != new_cd:
            fields[5] = str(new_cd)
            result.append("GRID," + ",".join(fields[:8]).rstrip(","))
            changes.append((grid, old_cd, new_cd))
        else:
            result.extend(block)
    missing_grids = sorted(set(requested) - found)
    if missing_grids:
        raise ValueError("找不到响应节点 GRID：%s。" % ",".join(map(str, missing_grids)))
    return result, changes


def align_dynamic_response_coordinates(lines, dampers, winds):
    """Align wind input GRID coordinates before nonlinear cards are built.

    CBUSH nonlinear damping now uses an independent relative SPOINT and does
    not rewrite either endpoint GRID CD.
    """
    requests = []
    for index, wind in enumerate(winds, 1):
        sensor = _positive_int(wind.get("sensor_grid", ""), "第%s个风阻传感节点" % index)
        coordinate_text = str(wind.get("coordinate_id", "")).strip()
        if not re.fullmatch(r"\d+", coordinate_text):
            raise ValueError("第%s个风阻方向坐标系必须为非负整数 CID。" % index)
        requests.append((sensor, int(coordinate_text), "第%s个风阻" % index))
    return _align_grid_displacement_coordinates(lines, requests)


def align_cbush_coordinate_systems(lines, dampers):
    """Rewrite selected CBUSH CIDs so PBUSH K/B/GE use the chosen local axes."""
    requested = {}
    for index, damper in enumerate(dampers, 1):
        eids = parse_element_ids(damper.get("element", ""), "第%s个阻尼CBUSH" % index)
        text = str(damper.get("element_coordinate_id", "")).strip()
        if not text:
            continue
        if not re.fullmatch(r"\d+", text):
            raise ValueError("CBUSH %s 的局部坐标系必须为非负整数 CID。" % ",".join(map(str, eids)))
        coordinate_id = int(text)
        for eid in eids:
            if eid in requested and requested[eid] != coordinate_id:
                raise ValueError(
                    "CBUSH %s 不能同时使用 CID %s 和 CID %s。"
                    % (eid, requested[eid], coordinate_id)
                )
            requested[eid] = coordinate_id
    if not requested:
        return list(lines), []
    frames, _unsupported = rectangular_coordinate_frames(lines)
    missing = sorted(set(requested.values()) - set(frames))
    if missing:
        raise ValueError(
            "CBUSH局部坐标系不存在或不是可用的CORD2R：%s。" % ",".join(map(str, missing))
        )
    result = []
    found = set()
    changes = []
    for block in _card_blocks(lines):
        fields = _block_data_fields(block)
        if (
            card_name(block[0]) != "CBUSH"
            or not fields
            or not re.fullmatch(r"\d+", fields[0] or "")
            or int(fields[0]) not in requested
        ):
            result.extend(block)
            continue
        eid = int(fields[0])
        while len(fields) < 8:
            fields.append("")
        old_text = fields[7]
        old_cid = int(old_text) if re.fullmatch(r"\d+", old_text or "") else None
        new_cid = requested[eid]
        found.add(eid)
        if old_cid != new_cid:
            fields[7] = str(new_cid)
            result.append("CBUSH," + ",".join(fields).rstrip(","))
            changes.append((eid, "未定义" if old_cid is None else old_cid, new_cid))
        else:
            result.extend(block)
    missing_elements = sorted(set(requested) - found)
    if missing_elements:
        raise ValueError("找不到CBUSH单元：%s。" % ",".join(map(str, missing_elements)))
    return result, changes


def _normalize_vector(vector, label="向量"):
    length = sum(value * value for value in vector) ** 0.5
    if length <= 1.0e-14:
        raise ValueError(label + "长度为零。")
    return tuple(value / length for value in vector)


def rectangular_coordinate_frames(lines):
    """Resolve CORD2R frames to basic coordinates.

    Each returned frame stores its origin and the three local unit axes in the
    basic system.  Recursive RID references are supported; cylindrical and
    spherical systems are deliberately rejected where a constant vector basis
    is required.
    """
    raw = {}
    unsupported = set()
    for block in _card_blocks(lines):
        name = card_name(block[0])
        if name not in {"CORD2R", "CORD2C", "CORD2S"}:
            continue
        fields = _block_data_fields(block)
        if not fields or not re.fullmatch(r"\d+", fields[0] or ""):
            continue
        cid = int(fields[0])
        if name != "CORD2R":
            unsupported.add(cid)
            continue
        if len(fields) < 11:
            raise ValueError("CORD2R %s 字段不完整。" % cid)
        rid = int(fields[1]) if fields[1] else 0
        values = tuple(nastran_number(value) for value in fields[2:11])
        raw[cid] = (rid, values[0:3], values[3:6], values[6:9])

    identity = {
        "origin": (0.0, 0.0, 0.0),
        "axes": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    }
    resolved = {0: identity}

    def local_vector(frame, vector):
        return tuple(
            sum(frame["axes"][axis][component] * vector[axis] for axis in range(3))
            for component in range(3)
        )

    def local_point(frame, point):
        vector = local_vector(frame, point)
        return tuple(frame["origin"][index] + vector[index] for index in range(3))

    def resolve(cid, trail=()):
        if cid in resolved:
            return resolved[cid]
        if cid in unsupported:
            raise ValueError("坐标系 CID %s 不是矩形 CORD2R，不能用于固定方向分量。" % cid)
        if cid not in raw:
            raise ValueError("找不到矩形坐标系 CORD2R %s。" % cid)
        if cid in trail:
            raise ValueError("CORD2R 存在循环 RID 引用：%s。" % cid)
        rid, a_local, b_local, c_local = raw[cid]
        parent = resolve(rid, trail + (cid,))
        a = local_point(parent, a_local)
        b = local_point(parent, b_local)
        c = local_point(parent, c_local)
        z_axis = _normalize_vector(_subtract(b, a), "CORD2R %s 的 Z 轴" % cid)
        y_axis = _normalize_vector(_cross(z_axis, _subtract(c, a)), "CORD2R %s 的 Y 轴" % cid)
        x_axis = _normalize_vector(_cross(y_axis, z_axis), "CORD2R %s 的 X 轴" % cid)
        resolved[cid] = {"origin": a, "axes": (x_axis, y_axis, z_axis)}
        return resolved[cid]

    for cid in sorted(raw):
        resolve(cid)
    return resolved, unsupported


def coordinate_vector_to_basic(frames, cid, vector):
    cid = int(cid)
    if cid not in frames:
        raise ValueError("找不到可用的矩形坐标系 CID %s。" % cid)
    axes = frames[cid]["axes"]
    return tuple(
        sum(axes[axis][component] * vector[axis] for axis in range(3)) for component in range(3)
    )


def basic_vector_to_coordinate(frames, cid, vector):
    cid = int(cid)
    if cid not in frames:
        raise ValueError("找不到可用的矩形坐标系 CID %s。" % cid)
    return tuple(
        sum(vector[component] * axis[component] for component in range(3))
        for axis in frames[cid]["axes"]
    )


def coordinate_point_to_basic(frames, cid, point):
    vector = coordinate_vector_to_basic(frames, cid, point)
    origin = frames[int(cid)]["origin"]
    return tuple(origin[index] + vector[index] for index in range(3))


def selected_coordinate_id(value, grid_cd, label="坐标系"):
    """Read a numeric CID; accept legacy AUTO data without exposing it in UI."""
    text = str(value if value is not None else "AUTO").strip().upper()
    if text in {"", "AUTO", "GRID CD", "节点CD"}:
        return int(grid_cd)
    if not re.fullmatch(r"\d+", text):
        raise ValueError(label + "必须为非负整数 CID。")
    return int(text)


def local_coordinate_cards(item):
    """Validate one three-point rectangular frame and write a compact CORD2R.

    MSC Nastran defines A as the origin, A->B as local Z, and the A/B/C
    plane as local XZ. Three short free-field rows avoid line-length problems
    in older readers.
    """
    cid = _positive_int(item.get("cid", ""), "局部坐标系 CID")
    if cid > 99999999:
        raise ValueError("局部坐标系 CID 不能超过 99999999。")
    rid_text = str(item.get("rid", "0") or "0").strip()
    if not re.fullmatch(r"\d+", rid_text):
        raise ValueError("参考坐标系 RID 必须为非负整数。")
    rid = int(rid_text)
    if rid > 99999999:
        raise ValueError("参考坐标系 RID 不能超过 99999999。")
    points = []
    for name in ("a", "b", "c"):
        raw = item.get(name, ())
        if isinstance(raw, str):
            raw = [part.strip() for part in raw.replace("，", ",").split(",")]
        if len(raw) != 3:
            raise ValueError("%s 点必须填写 X、Y、Z 三个坐标。" % name.upper())
        try:
            point = tuple(float(value) for value in raw)
        except (TypeError, ValueError):
            raise ValueError("%s 点坐标必须是数字。" % name.upper())
        if not all(math.isfinite(value) for value in point):
            raise ValueError("%s 点坐标必须是有限数值。" % name.upper())
        points.append(point)
    a, b, c = points
    _normalize_vector(_subtract(b, a), "A→B（局部 Z 轴）")
    _normalize_vector(_cross(_subtract(b, a), _subtract(c, a)), "A、B、C 三点确定的平面法向")
    values = [[nas_real(value) for value in point] for point in points]
    return [
        "CORD2R,%s,%s,%s" % (cid, rid, ",".join(values[0])),
        "," + ",".join(values[1]),
        "," + ",".join(values[2]),
    ]


def install_local_coordinate_systems(lines, items):
    """Append user-created CORD2R entries and return fully resolved frames."""
    result = list(lines)
    existing_ids = set()
    for block in _card_blocks(result):
        if card_name(block[0]) not in {"CORD2R", "CORD2C", "CORD2S"}:
            continue
        fields = _block_data_fields(block)
        if fields and re.fullmatch(r"\d+", fields[0] or ""):
            existing_ids.add(int(fields[0]))
    added_ids = set()
    for item in items or []:
        cid = _positive_int(item.get("cid", ""), "局部坐标系 CID")
        if cid in existing_ids or cid in added_ids:
            raise ValueError("局部坐标系 CID %s 已存在，不能重复定义。" % cid)
        added_ids.add(cid)
        result.extend(local_coordinate_cards(item))
    frames, unsupported = rectangular_coordinate_frames(result)
    for item in items or []:
        rid = int(str(item.get("rid", "0") or "0"))
        if rid in unsupported:
            raise ValueError("参考坐标系 RID %s 不是矩形 CORD2R。" % rid)
        if rid not in frames:
            raise ValueError("找不到参考坐标系 RID %s。" % rid)
    return result, frames


def normalize_free_field_cord2r_reals(lines):
    """Write free-field CORD2R A/B/C values as strict Nastran reals.

    MSC Nastran 2020 rejects exact integer tokens such as ``0`` and ``-1``
    in these real fields (USER FATAL 9994). IDs, comments and every other
    card remain unchanged.
    """
    result = []
    for line in lines:
        body, marker, comment = line.partition("$")
        if card_name(body) != "CORD2R" or "," not in body:
            result.append(line)
            continue
        gap = body[len(body.rstrip()) :]
        fields = body.rstrip().split(",")
        # CORD2R,CID,RID,A1,A2,A3,B1,B2,B3,C1,C2,C3
        for index in range(3, min(12, len(fields))):
            value = fields[index].strip()
            if re.fullmatch(r"[+-]?\d+", value):
                fields[index] = value + "."
        rebuilt = ",".join(fields).rstrip()
        result.append(rebuilt + ((gap + "$" + comment) if marker else ""))
    return result


def _wind_geometry_inventory(lines):
    frames, unsupported = rectangular_coordinate_frames(lines)
    grids = {}
    elements = {}
    for block in _card_blocks(lines):
        name = card_name(block[0])
        fields = _block_data_fields(block)
        if name == "GRID" and len(fields) >= 5 and re.fullmatch(r"\d+", fields[0] or ""):
            grid = int(fields[0])
            cp = int(fields[1]) if fields[1] else 0
            cd = int(fields[5]) if len(fields) > 5 and fields[5] else 0
            try:
                local_xyz = tuple(nastran_number(value) for value in fields[2:5])
                if cp in unsupported:
                    raise ValueError("GRID %s 使用非矩形 CP=%s。" % (grid, cp))
                xyz = coordinate_point_to_basic(frames, cp, local_xyz)
            except ValueError:
                continue
            grids[grid] = {"cp": cp, "cd": cd, "xyz": xyz}
        elif name in {"CQUAD4", "CTRIA3"}:
            required = 6 if name == "CQUAD4" else 5
            if len(fields) >= required and all(
                re.fullmatch(r"\d+", value or "") for value in fields[:required]
            ):
                eid = int(fields[0])
                count = 4 if name == "CQUAD4" else 3
                elements[eid] = {
                    "type": name,
                    "nodes": [int(value) for value in fields[2 : 2 + count]],
                }
    return grids, elements, frames


def _free_field_card(name, fields):
    """Serialize a modified card with safe eight-data-field continuations."""
    values = list(fields)
    while values and not values[-1]:
        values.pop()
    rows = [name + ("," + ",".join(values[:8]) if values[:8] else "")]
    for index in range(8, len(values), 8):
        rows.append("+," + ",".join(values[index : index + 8]))
    return rows


def _cross(left, right):
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def _subtract(left, right):
    return tuple(a - b for a, b in zip(left, right))


def _element_area_normal(eid, element, grids):
    nodes = element["nodes"]
    missing = [node for node in nodes if node not in grids]
    if missing:
        raise ValueError("受风单元 %s 引用的 GRID 不存在：%s" % (eid, ",".join(map(str, missing))))
    points = [grids[node]["xyz"] for node in nodes]
    first = _cross(_subtract(points[1], points[0]), _subtract(points[2], points[0]))
    if len(points) == 4:
        second = _cross(_subtract(points[2], points[0]), _subtract(points[3], points[0]))
        area_vector = tuple((a + b) * 0.5 for a, b in zip(first, second))
    else:
        area_vector = tuple(value * 0.5 for value in first)
    area = sum(value * value for value in area_vector) ** 0.5
    if area <= 1e-16:
        raise ValueError("受风单元 %s 的面积为零或节点顺序无效。" % eid)
    return area, tuple(value / area for value in area_vector)


def _rotate_global(vector, axis, angle):
    axis = _normalize_vector(tuple(axis), "旋转轴")
    cosine, sine = math.cos(angle), math.sin(angle)
    cross = _cross(axis, vector)
    dot = sum(axis[index] * vector[index] for index in range(3))
    return tuple(
        vector[index] * cosine + cross[index] * sine + axis[index] * dot * (1.0 - cosine)
        for index in range(3)
    )


def _linear_value(points, x):
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for index in range(len(points) - 1):
        x1, y1 = points[index]
        x2, y2 = points[index + 1]
        if x1 <= x <= x2:
            ratio = (x - x1) / (x2 - x1)
            return y1 + ratio * (y2 - y1)
    return points[-1][1]


def _wind_angles(points, minimum, maximum, step):
    if minimum >= maximum:
        raise ValueError("风阻有效最小角度必须小于最大角度。")
    if step <= 0:
        raise ValueError("风阻内部角度步长必须大于0。")
    if points[0][0] < minimum or points[-1][0] > maximum:
        raise ValueError("风阻曲线的数据点必须位于有效角度范围内。")
    count = int(math.floor((maximum - minimum) / step + 1e-10))
    angles = {minimum, maximum}
    angles.update(minimum + index * step for index in range(count + 1))
    angles.update(angle for angle, _magnitude in points)
    return sorted(angle for angle in angles if minimum <= angle <= maximum)


def add_element_winds(bulk, winds, compact_ids=False):
    """Generate response-dependent wind forces from shell elements or GRIDs."""
    if not winds:
        return list(bulk), []
    result = list(bulk)
    grids, elements, frames = _wind_geometry_inventory(result)
    prepared = []
    output_nodes = set()
    summary = []
    for index, wind in enumerate(winds, 1):
        name = str(wind.get("name", "")).strip() or "风阻%d" % index
        target_type = str(wind.get("target_type", "ELEMENT") or "ELEMENT").upper()
        if target_type not in {"ELEMENT", "GRID"}:
            raise ValueError("风阻作用目标必须为壳单元或节点。")
        eids = parse_wind_elements(wind.get("elements", "")) if target_type == "ELEMENT" else []
        target_nodes = parse_grid_ids(wind.get("nodes", "")) if target_type == "GRID" else []
        sensor = _positive_int(wind.get("sensor_grid", ""), "风阻传感节点")
        sensor_dof = _positive_int(wind.get("sensor_dof", ""), "风阻传感转动自由度")
        if sensor_dof not in {4, 5, 6}:
            raise ValueError("风阻传感自由度必须为转动分量4、5或6。")
        if sensor not in grids:
            raise ValueError("风阻传感节点 GRID %s 不存在。" % sensor)
        quantity = str(wind.get("quantity", "PRESSURE")).upper()
        if target_type == "GRID" and quantity != "FORCE":
            raise ValueError("节点等效风阻必须使用 FORCE（每个节点的等效总力）。")
        input_unit, unit_factor = wind_unit_factor(quantity, wind.get("input_unit", ""))
        mode = str(wind.get("direction_mode", "NORMAL")).upper()
        allowed_modes = (
            {"NORMAL", "FIXED"}
            if target_type == "ELEMENT"
            else {"ELEMENT_NORMAL", "FOLLOWER", "FIXED"}
        )
        if mode not in allowed_modes:
            raise ValueError("壳单元风阻使用随动法向或固定方向；节点风阻使用随动向量或固定方向。")
        side = str(wind.get("side", "SPOS")).upper()
        if side not in {"SPOS", "SNEG"}:
            raise ValueError("风阻作用面必须为 SPOS 或 SNEG。")
        axis = str(wind.get("axis", "Z")).upper()
        if axis not in {"X", "Y", "Z"}:
            raise ValueError("风阻法向旋转轴必须为 X、Y 或 Z。")
        coordinate_id = selected_coordinate_id(
            wind.get("coordinate_id", grids[sensor]["cd"]), grids[sensor]["cd"], "风阻方向坐标系"
        )
        if coordinate_id not in frames:
            raise ValueError("风阻方向坐标系 CID %s 不是可用的 CORD2R。" % coordinate_id)
        if (
            mode in {"NORMAL", "FOLLOWER", "ELEMENT_NORMAL"}
            and sensor_dof != {"X": 4, "Y": 5, "Z": 6}[axis]
        ):
            raise ValueError(
                "随动方向模式中，旋转轴%s必须对应传感自由度%s。"
                % (axis, {"X": 4, "Y": 5, "Z": 6}[axis])
            )
        if (
            mode in {"NORMAL", "FOLLOWER", "ELEMENT_NORMAL"}
            and coordinate_id != grids[sensor]["cd"]
        ):
            raise ValueError(
                "随动风阻通过 GRID %s 的 R%s 读取转角，因此旋转轴坐标系 CID %s "
                "必须等于该节点的 CD=%s。"
                % (sensor, sensor_dof - 3, coordinate_id, grids[sensor]["cd"])
            )
        axis_vector = coordinate_vector_to_basic(
            frames,
            coordinate_id,
            {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}[axis],
        )
        vector = tuple(float(wind.get(key, "0")) for key in ("x", "y", "z"))
        norm = sum(value * value for value in vector) ** 0.5
        reference_element = None
        if mode == "ELEMENT_NORMAL":
            reference_element = _positive_int(
                wind.get("reference_element", ""), "风阻方向参考壳单元"
            )
            if reference_element not in elements:
                raise ValueError("找不到风阻方向参考壳单元 %s。" % reference_element)
            _reference_area, reference_normal = _element_area_normal(
                reference_element, elements[reference_element], grids
            )
            reference_sign = -1.0 if side == "SPOS" else 1.0
            vector = tuple(reference_sign * value for value in reference_normal)
        elif mode in {"FIXED", "FOLLOWER"}:
            if norm <= 0:
                raise ValueError("风阻方向向量不能为零。")
            vector = tuple(value / norm for value in vector)
            vector = coordinate_vector_to_basic(frames, coordinate_id, vector)
        entered_points = parse_wind_curve(wind.get("curve", ""))
        points = [(angle, magnitude * unit_factor) for angle, magnitude in entered_points]
        minimum = float(wind.get("min_angle", "-180"))
        maximum = float(wind.get("max_angle", "180"))
        step = float(wind.get("angle_step", "1"))
        angles = _wind_angles(points, minimum, maximum, step)
        geometry = []
        for eid in eids:
            if eid not in elements:
                raise ValueError("找不到受风壳单元 %s；当前支持 CQUAD4/CTRIA3。" % eid)
            area, normal = _element_area_normal(eid, elements[eid], grids)
            geometry.append((eid, elements[eid]["nodes"], area, normal))
            output_nodes.update(elements[eid]["nodes"])
        for node in target_nodes:
            if node not in grids:
                raise ValueError("找不到等效风阻节点 GRID %s。" % node)
            output_nodes.add(node)
        prepared.append(
            {
                "name": name,
                "eids": eids,
                "sensor": sensor,
                "target_type": target_type,
                "target_nodes": target_nodes,
                "reference_element": reference_element,
                "sensor_dof": sensor_dof,
                "quantity": quantity,
                "input_unit": input_unit,
                "mode": mode,
                "side": side,
                "axis": axis,
                "coordinate_id": coordinate_id,
                "axis_vector": axis_vector,
                "vector": vector,
                "points": points,
                "angles": angles,
                "geometry": geometry,
            }
        )
        si_unit = "Pa" if quantity == "PRESSURE" else "N"
        conversion = input_unit if input_unit == si_unit else "%s→%s" % (input_unit, si_unit)
        target_summary = (
            "%s个单元" % len(eids) if target_type == "ELEMENT" else "%s个节点" % len(target_nodes)
        )
        summary.append(
            "%s(%s,%s %s)"
            % (name, target_summary, "压力" if quantity == "PRESSURE" else "等效总力", conversion)
        )

    # User-defined physical wind replaces imported wind forces on the same
    # translational node/components while retaining unrelated damping NOLIN1.
    replaced_tables = set()
    filtered = []
    for block in _card_blocks(result):
        fields = card_fields(block[0])
        if (
            card_name(block[0]) == "NOLIN1"
            and len(fields) > 7
            and fields[1] == "9100"
            and fields[2].isdigit()
            and int(fields[2]) in output_nodes
            and fields[3] in {"1", "2", "3"}
        ):
            if fields[7].isdigit():
                replaced_tables.add(int(fields[7]))
            continue
        filtered.extend(block)
    result = filtered
    referenced = set()
    for line in result:
        if card_name(line) in {"NOLIN1", "NOLIN2", "NOLIN3", "NOLIN4"}:
            referenced.update(
                int(value) for value in card_fields(line)[2:] if re.fullmatch(r"\d+", value or "")
            )
    result = _remove_cards_with_ids(
        result, {"TABLED1", "TABLED2", "TABLED3", "TABLED4"}, replaced_tables - referenced
    )
    allocate = _sid_allocator(result, compact_ids)

    for sensor_key in sorted({(item["sensor"], item["sensor_dof"]) for item in prepared}):
        entries = [item for item in prepared if (item["sensor"], item["sensor_dof"]) == sensor_key]
        angles = sorted({angle for item in entries for angle in item["angles"]})
        contributions = {}
        for item in entries:
            sign = -1.0 if item["side"] == "SPOS" else 1.0
            for _eid, nodes, area, normal in item["geometry"]:
                for node in nodes:
                    contributions.setdefault(node, [[0.0] * len(angles) for _unused in range(3)])
                for angle_index, angle_degrees in enumerate(angles):
                    magnitude = _linear_value(item["points"], angle_degrees)
                    total = magnitude * area if item["quantity"] == "PRESSURE" else magnitude
                    direction = (
                        _rotate_global(normal, item["axis_vector"], math.radians(angle_degrees))
                        if item["mode"] == "NORMAL"
                        else item["vector"]
                    )
                    if item["mode"] == "NORMAL":
                        direction = tuple(sign * value for value in direction)
                    nodal = total / len(nodes)
                    for node in nodes:
                        local_direction = basic_vector_to_coordinate(
                            frames, grids[node]["cd"], direction
                        )
                        for component in range(3):
                            contributions[node][component][angle_index] += (
                                nodal * local_direction[component]
                            )
            for node in item["target_nodes"]:
                contributions.setdefault(node, [[0.0] * len(angles) for _unused in range(3)])
                for angle_index, angle_degrees in enumerate(angles):
                    magnitude = _linear_value(item["points"], angle_degrees)
                    direction = (
                        _rotate_global(
                            item["vector"], item["axis_vector"], math.radians(angle_degrees)
                        )
                        if item["mode"] in {"FOLLOWER", "ELEMENT_NORMAL"}
                        else item["vector"]
                    )
                    local_direction = basic_vector_to_coordinate(
                        frames, grids[node]["cd"], direction
                    )
                    for component in range(3):
                        contributions[node][component][angle_index] += (
                            magnitude * local_direction[component]
                        )
        curve_ids = {}
        for node in sorted(contributions):
            for component in range(3):
                curve = tuple(
                    (math.radians(angle), contributions[node][component][index])
                    for index, angle in enumerate(angles)
                )
                key = tuple((round(x, 12), round(y, 12)) for x, y in curve)
                if key not in curve_ids:
                    curve_ids[key] = allocate()
                    result.extend(tabled1(curve_ids[key], list(curve)))
                result.append(
                    "NOLIN1,9100,%s,%s,1.,%s,%s,%s"
                    % (node, component + 1, sensor_key[0], sensor_key[1], curve_ids[key])
                )
    return result, summary


def _replace_element_pid(line, new_pid):
    body, marker, comment = line.partition("$")
    if "," in body:
        fields = body.rstrip().split(",")
        fields[2] = str(new_pid)
        result = ",".join(fields)
    elif body[:8].strip().endswith("*"):
        result = body[:24] + ("%16s" % new_pid) + body[40:]
    else:
        result = body[:16] + ("%8s" % new_pid) + body[24:]
    return result.rstrip() + (("$" + comment) if marker else "")


def _clone_pbush_with_b(block, new_pid, component, coefficient, clear_other=False):
    sections = []
    for index, line in enumerate(block):
        fields = card_fields(line)
        values = fields[2:] if index == 0 else fields[1:]
        if index > 0:
            while values and not values[0]:
                values.pop(0)
        if values and values[0].upper() in {"K", "B", "GE", "RCV", "M", "T"}:
            sections.append([values[0].upper()] + values[1:])
    b_section = next((row for row in sections if row[0] == "B"), None)
    if b_section is None:
        b_section = ["B"] + [""] * 6
        sections.append(b_section)
    while len(b_section) < 7:
        b_section.append("")
    if clear_other:
        b_section[1:7] = [""] * 6
    b_section[component] = nas_real(coefficient)
    first, remaining = sections[0], sections[1:]
    rows = ["PBUSH,%s,%s" % (new_pid, ",".join(first))]
    # PBUSH continuation retains the blank PID field before the next flag.
    rows.extend("+,," + ",".join(section) for section in remaining)
    return rows


def _grid_is_directly_fixed(lines, grid, dof):
    for line in lines:
        name = card_name(line)
        fields = card_fields(line)
        if name == "SPC1" and len(fields) > 3 and str(dof) in fields[2]:
            tokens = fields[3:]
            expanded = set()
            index = 0
            while index < len(tokens):
                if re.fullmatch(r"\d+", tokens[index] or ""):
                    start = int(tokens[index])
                    if (
                        index + 2 < len(tokens)
                        and tokens[index + 1].upper() == "THRU"
                        and re.fullmatch(r"\d+", tokens[index + 2] or "")
                    ):
                        expanded.update(range(start, int(tokens[index + 2]) + 1))
                        index += 3
                    else:
                        expanded.add(start)
                        index += 1
                else:
                    index += 1
            if grid in expanded:
                return True
        elif name == "SPC" and len(fields) > 3:
            for index in range(2, len(fields) - 1, 3):
                if fields[index] == str(grid) and str(dof) in fields[index + 1]:
                    return True
    return False


def _dependent_constraint_dofs(lines):
    """Return GRID components already dependent on MPC/RBE equations."""
    dependent = set()
    for block in _card_blocks(lines):
        name = card_name(block[0])
        fields = _block_data_fields(block)
        if name == "MPC" and len(fields) >= 3:
            if str(fields[1]).isdigit() and str(fields[2]) in set("123456"):
                dependent.add((int(fields[1]), int(fields[2])))
        elif name == "RBE2" and len(fields) >= 4:
            components = str(fields[2])
            for value in fields[3:]:
                if str(value).isdigit():
                    dependent.update(
                        (int(value), int(dof)) for dof in components if dof in "123456"
                    )
        elif name == "RBE3" and len(fields) >= 3:
            if str(fields[1]).isdigit():
                dependent.update(
                    (int(fields[1]), int(dof)) for dof in str(fields[2]) if dof in "123456"
                )
    return dependent


def _relative_damper_cards(
    lines, eid, ga, gb, component, points, allocate, grids, frames, relative_sign=1.0
):
    """Build an independent relative coordinate and a conjugate NOLIN1 load.

    One physical endpoint component is replaced by an equivalent coordinate
    transformation.  The independent SPOINT is exactly the CBUSH relative
    translation/rotation in the selected local direction, so a nonlinear load
    applied to it produces equal-and-opposite endpoint forces or moments.
    """
    element_block = next(
        (
            block
            for block in _card_blocks(lines)
            if card_name(block[0]) == "CBUSH" and _card_primary_id(block[0]) == eid
        ),
        None,
    )
    if element_block is None:
        raise ValueError("找不到 CBUSH 单元 %s。" % eid)
    fields = _block_data_fields(element_block)
    if len(fields) < 8 or not re.fullmatch(r"\d+", fields[7] or ""):
        raise ValueError("CBUSH %s 必须使用明确的矩形局部坐标系CID，才能建立相对速度曲线。" % eid)
    cid = int(fields[7])
    if cid not in frames:
        raise ValueError("CBUSH %s 的局部坐标系 CID %s 不是可用的CORD2R。" % (eid, cid))
    if ga not in grids or gb not in grids:
        raise ValueError("CBUSH %s 的端点GRID不完整。" % eid)

    axis_index = (component - 1) % 3
    axis_basic = frames[cid]["axes"][axis_index]
    first_dof = 1 if component <= 3 else 4
    terms = []
    coordinate_sign = -1.0 if float(relative_sign) < 0 else 1.0
    for grid, sign in ((ga, coordinate_sign), (gb, -coordinate_sign)):
        local_axis = basic_vector_to_coordinate(frames, grids[grid]["cd"], axis_basic)
        for offset, coefficient in enumerate(local_axis):
            value = sign * coefficient
            if abs(value) > 1.0e-12:
                terms.append((grid, first_dof + offset, value))

    endpoint_terms = {grid: [term for term in terms if term[0] == grid] for grid in (ga, gb)}
    endpoint_fixed = {
        grid: bool(endpoint_terms[grid])
        and all(_grid_is_directly_fixed(lines, term[0], term[1]) for term in endpoint_terms[grid])
        for grid in (ga, gb)
    }
    if endpoint_fixed[ga] != endpoint_fixed[gb]:
        # With one grounded endpoint the CBUSH relative coordinate is already
        # a single moving-grid coordinate in the common axis-aligned case.
        # Read that velocity directly, as the validated fixed-hinge deck did,
        # and avoid creating any helper MPC or SPOINT.
        moving_grid = gb if endpoint_fixed[ga] else ga
        moving = endpoint_terms[moving_grid]
        dominant = [term for term in moving if abs(abs(term[2]) - 1.0) < 1.0e-10]
        residual = [term for term in moving if abs(term[2]) >= 1.0e-10 and term not in dominant]
        if len(dominant) == 1 and not residual:
            _grid, moving_dof, sign = dominant[0]
            direct_points = [(x / sign, sign * y) for x, y in points]
            direct_points.sort(key=lambda item: item[0])
            table_sid = allocate()
            cards = tabled1(table_sid, direct_points)
            cards.append(
                "NOLIN1,9100,%s,%s,1.,%s,%s,%s"
                % (moving_grid, moving_dof, moving_grid, moving_dof + 10, table_sid)
            )
            return cards, None, moving_grid

    unavailable = _dependent_constraint_dofs(lines)
    candidates = [
        term
        for term in terms
        if (term[0], term[1]) not in unavailable
        and not _grid_is_directly_fixed(lines, term[0], term[1])
    ]
    if not candidates:
        raise ValueError(
            "CBUSH %s 两端用于相对阻尼的自由度均已是约束从属项，无法建立辅助相对自由度。" % eid
        )
    dependent = max(candidates, key=lambda item: abs(item[2]))
    ordered = [dependent] + [term for term in terms if term != dependent]

    spoint = allocate()
    mpc_sid = allocate()
    table_sid = allocate()
    flat = []
    for grid, dof, coefficient in ordered:
        flat.extend((str(grid), str(dof), nas_real(coefficient)))
    flat.extend((str(spoint), "0", "-1."))
    mpc_rows = ["MPC,%s,%s" % (mpc_sid, ",".join(flat[:6])) + " $ BDFCONV_RELDAMP"]
    for offset in range(6, len(flat), 6):
        # MPC continuation field 2 is reserved.  MSC Nastran therefore needs
        # the next G/C/A triplet to start in field 3 ("+,,G,C,A"), just as G1
        # starts after SID on the first line.  Omitting this blank shifts G to
        # field 2 and makes the whole continuation illegal.
        mpc_rows.append("+,," + ",".join(flat[offset : offset + 6]))
    cards = ["SPOINT,%s" % spoint]
    cards.extend(mpc_rows)
    cards.extend(tabled1(table_sid, points))
    cards.append("NOLIN1,9100,%s,0,1.,%s,10,%s" % (spoint, spoint, table_sid))
    return cards, mpc_sid, spoint


def add_element_dampers(bulk, dampers, compact_ids=False):
    """Clone PBUSH per selected CBUSH and add optional velocity-force curves."""
    if not dampers:
        return bulk, []
    result = list(bulk)
    grids, _elements, frames = _wind_geometry_inventory(result)
    allocate = _sid_allocator(result, compact_ids)
    used_elements = set()
    summary = []
    for index, damper in enumerate(dampers, 1):
        requested_eids = parse_element_ids(damper.get("element", ""), "第%s个阻尼单元" % index)
        component = _positive_int(damper.get("component", ""), "阻尼方向分量")
        if component not in range(1, 7):
            raise ValueError("阻尼方向分量必须为1到6。")
        coefficient = float(damper.get("coefficient", ""))
        if coefficient < 0:
            raise ValueError("线性阻尼系数不能小于0。")
        curve_text = str(damper.get("curve", "")).strip()
        shared_property = str(damper.get("shared_property", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        clear_other_b = str(damper.get("clear_other_b", "0")).strip().lower() not in {
            "0",
            "false",
            "no",
            "off",
        }
        relative_sign = float(damper.get("relative_sign", "1") or "1")
        velocity_mode = str(damper.get("velocity_mode", "RELATIVE")).strip().upper()
        if velocity_mode not in {"RELATIVE", "ABSOLUTE"}:
            raise ValueError("阻尼速度方式必须为RELATIVE或ABSOLUTE。")
        absolute_grid = None
        absolute_dof = None
        if velocity_mode == "ABSOLUTE":
            absolute_grid = _positive_int(
                damper.get("absolute_grid", damper.get("grid", "")), "绝对阻尼节点"
            )
            absolute_dof = _positive_int(
                damper.get("absolute_dof", damper.get("dof", "")), "绝对阻尼方向"
            )
            if absolute_dof not in range(1, 7):
                raise ValueError("绝对阻尼方向必须为1到6。")
            if absolute_grid not in grids:
                raise ValueError("绝对阻尼节点GRID %s不存在。" % absolute_grid)

        # PBUSH B depends on relative endpoint velocity. Absolute damping is
        # represented by a grounded CDAMP1/PDAMP instead, so PBUSH B is zero.
        pbush_coefficient = 0.0 if velocity_mode == "ABSOLUTE" else coefficient

        selected = []
        for eid in requested_eids:
            element_line_index = next(
                (
                    i
                    for i, line in enumerate(result)
                    if card_name(line) == "CBUSH" and _card_primary_id(line) == eid
                ),
                None,
            )
            if element_line_index is None:
                raise ValueError("找不到 CBUSH 单元 %s；当前版本按CBUSH/PBUSH生成阻尼。" % eid)
            element_fields = _card_data_fields(result[element_line_index])
            if len(element_fields) < 4 or not all(
                re.fullmatch(r"\d+", value or "") for value in element_fields[:4]
            ):
                raise ValueError("无法读取 CBUSH %s 的PID和端点。" % eid)
            old_pid, ga, gb = map(int, element_fields[1:4])
            selected.append((eid, element_line_index, old_pid, ga, gb))
        curve_members = list(selected)

        requested_pids = {item[2] for item in selected}
        if shared_property:
            selected = []
            for line_index, line in enumerate(result):
                if card_name(line) != "CBUSH":
                    continue
                fields = _card_data_fields(line)
                if (
                    len(fields) >= 4
                    and all(re.fullmatch(r"\d+", value or "") for value in fields[:4])
                    and int(fields[1]) in requested_pids
                ):
                    selected.append(
                        (int(fields[0]), line_index, int(fields[1]), int(fields[2]), int(fields[3]))
                    )

        duplicate = sorted(set(requested_eids) & used_elements)
        if duplicate:
            raise ValueError("阻尼单元 %s 被重复添加。" % ",".join(map(str, duplicate)))
        used_elements.update(requested_eids)

        by_pid = {}
        for item in selected:
            by_pid.setdefault(item[2], []).append(item)
        for old_pid, members in by_pid.items():
            property_block = next(
                (
                    block
                    for block in _card_blocks(result)
                    if card_name(block[0]) == "PBUSH" and _card_primary_id(block[0]) == old_pid
                ),
                None,
            )
            if property_block is None:
                raise ValueError("CBUSH %s 引用的 PBUSH %s 不存在。" % (members[0][0], old_pid))
            if shared_property:
                replacement = _clone_pbush_with_b(
                    property_block, old_pid, component, pbush_coefficient, clear_other_b
                )
                replacement.extend(line for line in property_block if line.lstrip().startswith("$"))
                rebuilt = []
                for block in _card_blocks(result):
                    if card_name(block[0]) == "PBUSH" and _card_primary_id(block[0]) == old_pid:
                        rebuilt.extend(replacement)
                    else:
                        rebuilt.extend(block)
                result = rebuilt
            else:
                new_pid = allocate()
                for _eid, line_index, _pid, _ga, _gb in members:
                    result[line_index] = _replace_element_pid(result[line_index], new_pid)
                result.extend(
                    _clone_pbush_with_b(
                        property_block, new_pid, component, pbush_coefficient, clear_other_b
                    )
                )

        if velocity_mode == "ABSOLUTE" and coefficient:
            pdamp_pid = allocate()
            cdamp_eid = allocate()
            result.append("PDAMP,%s,%s" % (pdamp_pid, nas_real(coefficient)))
            result.append(
                "CDAMP1,%s,%s,%s,%s" % (cdamp_eid, pdamp_pid, absolute_grid, absolute_dof)
            )
            summary.append(
                "GRID %s:%s方向绝对线性阻尼=%g(PDAMP/CDAMP1接地)"
                % (absolute_grid, "角" if absolute_dof >= 4 else "平动", coefficient)
            )

        if curve_text:
            if len(curve_members) != 1:
                raise ValueError("一条非线性阻尼曲线只能对应一个CBUSH；请分别添加。")
            eid, _element_line_index, _old_pid, ga, gb = curve_members[0]
            points = parse_points(curve_text, 1.0)
            if velocity_mode == "ABSOLUTE":
                table_sid = allocate()
                result.extend(tabled1(table_sid, points))
                result.append(
                    "NOLIN1,9100,%s,%s,1.,%s,%s,%s"
                    % (absolute_grid, absolute_dof, absolute_grid, absolute_dof + 10, table_sid)
                )
                summary.append(
                    "CBUSH %s:非线性曲线读取GRID %s的绝对%s速度"
                    % (eid, absolute_grid, "角" if absolute_dof >= 4 else "平动")
                )
            else:
                cards, _mpc_sid, spoint = _relative_damper_cards(
                    result, eid, ga, gb, component, points, allocate, grids, frames, relative_sign
                )
                result.extend(cards)
                if _mpc_sid is None:
                    summary.append(
                        "CBUSH %s:固定端条件下直接读取GRID %s的%s速度(无辅助MPC)"
                        % (eid, spoint, "角" if component >= 4 else "")
                    )
                else:
                    summary.append(
                        "CBUSH %s:非线性曲线读取两端相对%s速度(SPOINT %s)"
                        % (eid, "角" if component >= 4 else "", spoint)
                    )
        summary.append(
            "CBUSH %s:B%s=%g%s"
            % (
                ",".join(str(item[0]) for item in selected),
                component,
                pbush_coefficient,
                "（共用PBUSH）" if shared_property else "",
            )
        )
    return result, summary


OUTPUT_PROFILES = {
    "OP2 + HDF5": ("MDLPRM,HDF5,2", "PARAM,POST,-2"),
    "OP2": ("MDLPRM,HDF5,0", "PARAM,POST,-2"),
    "原设置 POST=1": ("MDLPRM,HDF5,0", "PARAM,POST,1"),
}


def _remove_generated_header_bulk(lines):
    result = []
    for block in _card_blocks(lines):
        first = block[0]
        name = card_name(first)
        fields = [item.upper() for item in card_fields(first)]
        if name == "MDLPRM":
            values = _block_data_fields(block)
            keep = [
                v
                for i in range(0, len(values), 2)
                if values[i].upper() != "HDF5"
                for v in values[i : i + 2]
            ]
            if keep:
                result.extend(_free_field_card("MDLPRM", keep))
            continue
        if name == "PARAM" and len(fields) > 1 and fields[1] in {"POST", "PRTMAXIM"}:
            continue
        result.extend(block)
    return result


def _bulk_has_sid(lines, names, sid):
    if sid is None:
        return True
    for line in lines:
        if card_name(line) not in names:
            continue
        fields = card_fields(line)
        if len(fields) > 1 and fields[1] == str(sid):
            return True
    return False


def constraint_inventory(case_lines, bulk_lines):
    """Return every SPC/MPC SID, its card types, and the active source SIDs."""
    families = {
        "SPC": {"SPC", "SPC1", "SPCADD"},
        "MPC": {"MPC", "MPCADD"},
    }
    result = {}
    for keyword, names in families.items():
        items = {}
        for line in bulk_lines:
            name = card_name(line)
            if name not in names:
                continue
            fields = card_fields(line)
            if len(fields) > 1 and re.fullmatch(r"\d+", fields[1]):
                items.setdefault(int(fields[1]), set()).add(name)
        result[keyword] = {
            "active": case_control_sid(case_lines, keyword),
            "items": {sid: tuple(sorted(types)) for sid, types in sorted(items.items())},
        }
    return result


def _selected_constraint_ids(settings, plural_key, legacy_key):
    """Read a GUI multi-selection while retaining compatibility with old calls."""
    if plural_key in settings:
        raw = settings.get(plural_key) or []
        if isinstance(raw, str):
            raw = re.findall(r"\d+", raw)
    else:
        value = str(settings.get(legacy_key, "")).strip()
        raw = [value] if value else []
    values = []
    for value in raw:
        sid = _positive_int(value, legacy_key.upper() + " ID")
        if sid not in values:
            values.append(sid)
    return values


def _unused_bulk_sid(lines, compact_ids=False):
    return _sid_allocator(lines, compact_ids)()


def _add_set_definitions(lines, add_card):
    definitions = {}
    for block in _card_blocks(lines):
        if card_name(block[0]) != add_card:
            continue
        sid = _card_primary_id(block[0])
        if sid is None:
            continue
        members = []
        for index, line in enumerate(block):
            fields = card_fields(line)
            values = fields[2:] if index == 0 else fields[1:]
            members.extend(int(value) for value in values if re.fullmatch(r"\d+", value))
        definitions[sid] = members
    return definitions


def _expanded_constraint_members(lines, add_card, selected):
    """Flatten selected ADD sets because MSC Nastran disallows nested ADD sets."""
    definitions = _add_set_definitions(lines, add_card)

    def expand(sid, trail):
        if sid not in definitions:
            return [sid]
        if sid in trail:
            raise ValueError("%s contains a circular reference at SID %s." % (add_card, sid))
        result = []
        for member in definitions[sid]:
            result.extend(expand(member, trail | {sid}))
        return result

    flattened = []
    for sid in selected:
        for member in expand(sid, set()):
            if member not in flattened:
                flattened.append(member)
    return flattened


def rebuild_constraint_families(lines, spc_sets, mpc_sets, compact_ids=False):
    """Replace all old constraint cards with complete edited source-set copies."""
    result = _remove_cards(lines, {"SPC", "SPC1", "SPCADD", "MPC", "MPCADD"})
    allocate = _sid_allocator(result, compact_ids)
    spc_ids, mpc_ids = [], []
    for constraint_set in spc_sets:
        sid = allocate()
        spc_ids.append(sid)
        for entry in constraint_set.get("entries", []):
            grids = sorted({int(value) for value in entry.get("grids", [])})
            dofs = normalize_constraint_dofs(entry.get("dofs", ""))
            value = str(entry.get("value", "0")).strip() or "0"
            float(value)
            if not grids:
                continue
            if float(value) == 0.0:
                result.append("SPC1,%s,%s,%s" % (sid, dofs, ",".join(map(str, grids[:6]))))
                for offset in range(6, len(grids), 6):
                    result.append("+,%s" % ",".join(map(str, grids[offset : offset + 6])))
            else:
                for grid in grids:
                    result.append("SPC,%s,%s,%s,%s" % (sid, grid, dofs, value))
    for constraint_set in mpc_sets:
        sid = allocate()
        mpc_ids.append(sid)
        for equation in constraint_set.get("equations", []):
            terms = equation.get("terms", [])
            if len(terms) < 2:
                raise ValueError("每个 MPC 方程必须至少包含两个节点自由度项。")
            fields = []
            for term in terms:
                grid = int(term.get("grid"))
                dof = normalize_constraint_dofs(term.get("dof", ""))
                coefficient = str(term.get("coefficient", "")).strip()
                float(coefficient)
                fields.extend((str(grid), dof, coefficient))
            result.append("MPC,%s,%s" % (sid, ",".join(fields[:6])))
            for offset in range(6, len(fields), 6):
                result.append("+,%s" % ",".join(fields[offset : offset + 6]))
    return result, spc_ids, mpc_ids


def _add_constraint_union(lines, card, selected, compact_ids=False):
    """Return the Case Control SID, creating an ADD card for a multi-selection."""
    if not selected:
        return None, None
    if len(selected) == 1:
        return selected[0], None
    sid = _unused_bulk_sid(lines, compact_ids)
    # An SPCADD/MPCADD may only refer to base SPC/SPC1 or MPC sets.  Expand
    # selected aggregate sets first instead of creating an invalid nested ADD.
    fields = [str(value) for value in _expanded_constraint_members(lines, card, selected)]
    if not fields:
        raise ValueError("Selected constraint sets do not contain any members.")
    generated = [card + "," + str(sid) + "," + ",".join(fields[:7])]
    for index in range(7, len(fields), 7):
        generated.append("+," + ",".join(fields[index : index + 7]))
    lines.extend(generated)
    return sid, sid


def parse_grid_ids(value):
    """Read GRID IDs and inclusive ranges such as ``10,12,20-24``."""
    result = []
    for token in re.split(r"[\s,;，；]+", str(value).strip()):
        if not token:
            continue
        match = re.fullmatch(r"(\d+)\s*(?:-|:|THRU)\s*(\d+)", token, re.I)
        if match:
            first, last = map(int, match.groups())
            if first <= 0 or last < first:
                raise ValueError("节点范围无效：" + token)
            values = range(first, last + 1)
        elif re.fullmatch(r"\d+", token) and int(token) > 0:
            values = [int(token)]
        else:
            raise ValueError("节点编号无效：" + token)
        for grid in values:
            if grid not in result:
                result.append(grid)
    if not result:
        raise ValueError("至少选择一个 GRID 节点。")
    return result


def normalize_constraint_dofs(value):
    """Return a canonical SPC component string containing digits 1 through 6."""
    text = "".join(re.findall(r"[1-6]", str(value)))
    if not text or re.sub(r"[1-6\s,;，；]+", "", str(value)):
        raise ValueError("位移约束自由度只能选择1～6，且至少选择一个。")
    return "".join(sorted(set(text), key=int))


def selected_mpc_dependent_dofs(lines, selected_ids):
    """Return dependent GRID/component pairs from the selected MPC equations."""
    if not selected_ids:
        return set()
    base_ids = set(_expanded_constraint_members(lines, "MPCADD", selected_ids))
    dependent = set()
    for block in _card_blocks(lines):
        first = block[0]
        if card_name(first) != "MPC" or _card_primary_id(first) not in base_ids:
            continue
        fields = card_fields(first)
        if len(fields) > 3 and fields[2].isdigit() and fields[3] in set("123456"):
            dependent.add((int(fields[2]), fields[3]))
    return dependent


def add_displacement_constraints(lines, constraints, forbidden_dofs=None, compact_ids=False):
    """Add GUI-defined zero-displacement SPC1 entries under one automatic SID."""
    if not constraints:
        return list(lines), None, []
    result = list(lines)
    available_grids = {_card_primary_id(line) for line in result if card_name(line) == "GRID"}
    prepared = []
    seen = set()
    for item in constraints:
        grids = parse_grid_ids(item.get("grids", item.get("grid", "")))
        dofs = normalize_constraint_dofs(item.get("dofs", ""))
        missing = [grid for grid in grids if grid not in available_grids]
        if missing:
            raise ValueError("源 BDF 中找不到位移约束节点：%s" % ",".join(map(str, missing)))
        for grid in grids:
            conflicts = [dof for dof in dofs if (grid, dof) in (forbidden_dofs or set())]
            if conflicts:
                raise ValueError(
                    "GRID %s 的自由度 %s 是所选 MPC 的从属自由度，不能同时添加 SPC；"
                    "请取消相应 MPC 或选择其他自由度。" % (grid, "".join(conflicts))
                )
            key = (grid, dofs)
            if key not in seen:
                prepared.append(key)
                seen.add(key)
    sid = _unused_bulk_sid(result, compact_ids)
    for grid, dofs in prepared:
        result.append("SPC1,%s,%s,%s" % (sid, dofs, grid))
    summary = ["GRID %s / %s" % (grid, dofs) for grid, dofs in prepared]
    return result, sid, summary


def _card_primary_id(line):
    fields = card_fields(line)
    return int(fields[1]) if len(fields) > 1 and fields[1].isdigit() else None


def complete_nonlinear_property_cards(lines):
    """Add only missing SOL 400 nonlinear property extensions.

    A PBAR/PBARL that a CBAR actually
    references gets PBARN1 with the C2/BAR/LCC large-rotation formulation;
    PSHELL -> PSHLN1,PID,1,1 plus the C3/C4 DCTN LDK continuation options;
    PCOMP/PCOMPG -> PSHLN1,PID; every PSLDN1 is completed with the C6/C8
    SOLID L continuation options.  Existing PBARN1/PSLDN1 cards keep their
    original fields and options; only a missing component option is appended.
    """
    bar_ids, bar_mids = set(), {}
    shell_ids, composite_ids, solid_ids = set(), set(), set()
    existing_bar, existing_shell, existing_solid = set(), set(), set()
    for block in _card_blocks(lines):
        first = block[0]
        name = card_name(first)
        pid = _card_primary_id(first)
        if pid is None:
            continue
        fields = _block_data_fields(block)
        if name in {"PBAR", "PBARL"}:
            bar_mids[pid] = fields[1] if len(fields) > 1 else ""
        elif name == "CBAR":
            if len(fields) > 1 and re.fullmatch(r"\d+", fields[1]):
                bar_ids.add(int(fields[1]))
        elif name == "PSHELL":
            shell_ids.add(pid)
        elif name in {"PCOMP", "PCOMPG"}:
            composite_ids.add(pid)
        elif name == "PSOLID":
            solid_ids.add(pid)
        elif name == "PBARN1":
            existing_bar.add(pid)
        elif name == "PSHLN1":
            existing_shell.add(pid)
        elif name == "PSLDN1":
            existing_solid.add(pid)
    applicable_bar = {pid for pid in bar_ids if pid in bar_mids}
    missing_bar = sorted(applicable_bar - existing_bar)
    missing_shell = sorted((shell_ids | composite_ids) - existing_shell)
    missing_solid = sorted(solid_ids - existing_solid)
    missing_bar_set = set(missing_bar)
    missing_shell_set = set(missing_shell)
    missing_solid_set = set(missing_solid)
    result = []
    index = 0
    while index < len(lines):
        line = lines[index]
        name = card_name(line)
        pid = _card_primary_id(line)
        result.append(line)
        index += 1
        # Keep every continuation belonging to the base property before the
        # generated extension.  Thus PBARN1/PSHLN1/PSLDN1 is the immediately
        # next card, including for large-field PSHELL and multi-line PCOMP
        # entries.
        block_start = len(result) - 1
        if name in {"PBAR", "PBARL", "PSHELL", "PCOMP", "PCOMPG", "PSOLID", "PBARN1", "PSLDN1"}:
            while index < len(lines) and is_continuation(lines[index]):
                result.append(lines[index])
                index += 1
        if name == "PBARN1" and pid in applicable_bar:
            fields = _block_data_fields(result[block_start:])
            options = {str(value).upper() for value in fields}
            # A PBARN1 that already carries its own continuation keeps it; only
            # a bare card is completed with the large-rotation formulation.
            if "C2" not in options and len(result) - block_start == 1:
                result.append("+,C2,BAR,LCC")
        if name == "PSLDN1":
            fields = _block_data_fields(result[block_start:])
            options = {str(value).upper() for value in fields}
            if "C6" not in options:
                result.append("+,C6,SOLID,L")
            if "C8" not in options:
                result.append("+,C8,SOLID,L")
        if pid is None:
            continue
        if name in {"PBAR", "PBARL"} and pid in missing_bar_set:
            result.extend(
                [
                    "PBARN1,%s,%s,,S" % (pid, bar_mids.get(pid, "")),
                    "+,C2,BAR,LCC",
                ]
            )
        elif name == "PSHELL" and pid in missing_shell_set:
            result.extend(
                [
                    "PSHLN1,%s,1,1" % pid,
                    "+,C3,DCTN,LDK",
                    "+,C4,DCTN,LDK",
                ]
            )
        elif name in {"PCOMP", "PCOMPG"} and pid in missing_shell_set:
            result.append("PSHLN1,%s" % pid)
        elif name == "PSOLID" and pid in missing_solid_set:
            result.extend(
                [
                    "PSLDN1,%s,1" % pid,
                    "+,C6,SOLID,L",
                    "+,C8,SOLID,L",
                ]
            )
    return result, len(missing_bar), len(missing_shell), len(missing_solid)


def _positive_int(value, label, allow_blank=False):
    text = str(value).strip()
    if allow_blank and not text:
        return None
    if not re.fullmatch(r"\d+", text) or int(text) <= 0:
        raise ValueError(label + "必须为正整数。")
    return int(text)


def convert_modal_dynamic(source, destination, target, settings):
    """Convert a complete single-file deck. Existing files are protected.

    Dynamic-to-modal conversion produces a standalone plain SOL 103 deck.
    Modal-to-dynamic reconstruction uses explicit load definitions instead of a
    hidden, commented copy of the source dynamic payload.
    """
    source, destination = Path(source), Path(destination)
    if target not in ("Modal", "Dynamic"):
        raise ValueError("目标工况必须为 Modal 或 Dynamic。")
    if source.resolve() == destination.resolve() or (
        destination.exists() and destination.samefile(source)
    ):
        raise ValueError("输出文件不能覆盖源文件。")
    text = source.read_text(encoding="utf-8-sig")
    profile = settings.get("output_profile", "OP2 + HDF5")
    if profile not in OUTPUT_PROFILES:
        raise ValueError("请指定有效的结果输出方案。")
    compact_ids = bool(settings.get("compact_ids", False))
    case_lines, bulk = split_model(text)
    bulk = normalize_free_field_cord2r_reals(bulk)
    bulk, _local_coordinate_frames = install_local_coordinate_systems(
        bulk, settings.get("local_coordinate_systems", [])
    )
    if settings.get("physical_transmissions") or settings.get("model_card_edits"):
        raise ValueError(
            "Model-specific transmission presets and desktop card edits require the original desktop converter."
        )
    bulk = [line for line in bulk if card_name(line) != "ENDDATA"]
    bulk = _remove_generated_header_bulk(bulk)
    spc_ids = _selected_constraint_ids(settings, "spc_ids", "spc")
    mpc_ids = _selected_constraint_ids(settings, "mpc_ids", "mpc")
    rebuilt_sets = settings.get("rebuilt_constraint_sets")
    if rebuilt_sets:
        bulk, spc_ids, mpc_ids = rebuild_constraint_families(
            bulk, rebuilt_sets.get("spc", []), rebuilt_sets.get("mpc", []), compact_ids
        )
    for spc_id in spc_ids:
        if not _bulk_has_sid(bulk, {"SPC", "SPC1", "SPCADD"}, spc_id):
            raise ValueError("源模型中找不到 SPC 集合 %s。" % spc_id)
    for mpc_id in mpc_ids:
        if not _bulk_has_sid(bulk, {"MPC", "MPCADD"}, mpc_id):
            raise ValueError("源模型中找不到 MPC 集合 %s。" % mpc_id)
    mpc_dependent_dofs = selected_mpc_dependent_dofs(bulk, mpc_ids)

    added_pbarn1 = added_pshln1 = added_psldn1 = 0
    physical_report = ""
    output_summary = []
    effective_spc_ids = list(spc_ids)
    displacement_summary = []
    displacement_constraints = [dict(item) for item in settings.get("displacement_constraints", [])]
    if target == "Modal":
        method = _positive_int(settings["method"], "METHOD/EIGRL ID")
        modes = _positive_int(settings["modes"], "模态阶数")
        msglvl = int(str(settings["msglvl"]).strip())
        if msglvl not in range(0, 4):
            raise ValueError("EIGRL MSGLVL 必须为 0、1、2 或 3。")
        v1 = float(settings["v1"])
        if not math.isfinite(v1) or v1 < 0:
            raise ValueError("最低频率不能小于 0。")
        v2_text = str(settings["v2"]).strip()
        v2 = float(v2_text) if v2_text else None
        if v2 is not None and (not math.isfinite(v2) or v2 <= v1):
            raise ValueError("最高频率必须大于最低频率；留空表示不设上限。")
        bulk = _pure_modal_bulk(bulk)
        bulk, displacement_sid, displacement_summary = add_displacement_constraints(
            bulk, settings.get("displacement_constraints", []), mpc_dependent_dofs, compact_ids
        )
        if displacement_sid is not None:
            effective_spc_ids.append(displacement_sid)
        spc, generated_spcadd = _add_constraint_union(
            bulk, "SPCADD", effective_spc_ids, compact_ids
        )
        mpc, generated_mpcadd = _add_constraint_union(bulk, "MPCADD", mpc_ids, compact_ids)
        eigrl = "EIGRL,{sid},{v1},{v2},{nd},{msg},,,MASS".format(
            sid=method, v1=nas_real(v1), v2="" if v2 is None else nas_real(v2), nd=modes, msg=msglvl
        )
        output_requests, output_selection = _output_control_settings(settings)
        output_sets, output_case, output_summary = output_control_requests(
            output_requests, output_selection, output_set_allocator(case_lines, bulk)
        )
        header = (
            [
                "SOL 103",
                "CEND",
                "TITLE = BDF CONVERTER - NORMAL MODES",
                "ECHO = NONE",
                "MPC = %s" % mpc if mpc is not None else "",
            ]
            + output_sets
            + [
                "SUBCASE 1",
                "  METHOD = %s" % method,
                "  SPC = %s" % spc if spc is not None else "",
                "  SPCFORCES(PLOT,SORT1,REAL) = ALL",
            ]
            + output_case
            + [
                "BEGIN BULK",
                *OUTPUT_PROFILES[profile],
                "PARAM,PRTMAXIM,YES",
                eigrl,
            ]
        )
        header = [line for line in header if line]
    else:
        bulk = _restore_dynamic_bulk(bulk)
        bulk = _remove_cards(bulk, {"EIGR", "EIGRL", "EIGC"})
        extra = [
            line.rstrip()
            for line in settings.get("dynamic_bulk", "").splitlines()
            if line.strip() and not line.lstrip().startswith(("#", "$"))
        ]
        if settings.get("physical_load_mode"):
            # Replace the old ordinary load chain, but deliberately retain
            # NOLIN/TABLED/NLMOPTS so NONLINEAR=9100 can remain independent.
            bulk = _remove_cards(bulk, PHYSICAL_DYNAMIC_CARDS)
            if extra:
                nolin_names = {"NOLIN1", "NOLIN2", "NOLIN3", "NOLIN4"}
                table_names = {"TABLED1", "TABLED2", "TABLED3", "TABLED4"}
                extra_nolin_ids = {
                    _card_primary_id(line) for line in extra if card_name(line) in nolin_names
                }
                extra_table_ids = {
                    _card_primary_id(line) for line in extra if card_name(line) in table_names
                }
                bulk = _remove_cards_with_ids(bulk, nolin_names, extra_nolin_ids)
                bulk = _remove_cards_with_ids(bulk, table_names, extra_table_ids)
                if any(card_name(line) == "NLMOPTS" for line in extra):
                    bulk = _remove_cards(bulk, {"NLMOPTS"})
                bulk.extend(extra)
            # Add user/default SPCs before relative damping is constructed.
            # Avoid selecting a fixed endpoint as the dependent term of the helper
            # MPC used to measure CBUSH relative velocity.
            bulk, displacement_sid, displacement_summary = add_displacement_constraints(
                bulk, displacement_constraints, mpc_dependent_dofs, compact_ids
            )
            if displacement_sid is not None:
                effective_spc_ids.append(displacement_sid)
            physical_dampers = settings.get("physical_dampers", [])
            physical_winds = settings.get("physical_winds", [])
            bulk, cbush_coordinate_changes = align_cbush_coordinate_systems(bulk, physical_dampers)
            bulk, response_coordinate_changes = align_dynamic_response_coordinates(
                bulk, physical_dampers, physical_winds
            )
            bulk, damping_summary = add_element_dampers(bulk, physical_dampers, compact_ids)
            relative_mpc_ids = sorted(
                {
                    _card_primary_id(line)
                    for line in bulk
                    if card_name(line) == "MPC"
                    and "BDFCONV_RELDAMP" in line
                    and _card_primary_id(line) is not None
                }
            )
            for relative_mpc_id in relative_mpc_ids:
                if relative_mpc_id not in mpc_ids:
                    mpc_ids.append(relative_mpc_id)
            mpc_dependent_dofs.update(selected_mpc_dependent_dofs(bulk, relative_mpc_ids))
            bulk, wind_summary = add_element_winds(bulk, physical_winds, compact_ids)
            generated_cards, generated = build_physical_dynamic_cards(
                bulk,
                list(settings.get("physical_loads", [])),
                settings["duration"],
                settings["dt"],
                compact_ids,
            )
            bulk.extend(generated_cards)
            loadset = generated["loadset"]
            dload = generated["dload"]
            nlstep = generated["nlstep"]
            nonlinear = (
                9100
                if _bulk_has_sid(bulk, {"NOLIN1", "NOLIN2", "NOLIN3", "NOLIN4"}, 9100)
                else None
            )
            response_report = (
                ",".join("GRID%s CD%s→%s" % item for item in response_coordinate_changes)
                or "无调整"
            )
            cbush_report = (
                ",".join("CBUSH%s CID%s→%s" % item for item in cbush_coordinate_changes) or "无调整"
            )
            physical_report = (
                "; 自动编号LOADSET=%s,DLOAD=%s,NLSTEP=%s; 载荷=%s; 阻尼=%s; 风阻=%s; 响应节点坐标=%s; CBUSH坐标=%s"
                % (
                    loadset,
                    dload,
                    nlstep,
                    ",".join(generated["summary"]),
                    ",".join(damping_summary) or "无新增",
                    ",".join(wind_summary) or "无新增",
                    response_report,
                    cbush_report,
                )
            )
        else:
            dload = _positive_int(settings["dload"], "DLOAD ID")
            nlstep = _positive_int(settings["nlstep"], "NLSTEP ID")
            loadset = _positive_int(settings["loadset"], "LOADSET ID", allow_blank=True)
            nonlinear = _positive_int(settings["nonlinear"], "NONLINEAR ID", allow_blank=True)
            if extra:
                bulk.extend(extra)
            if not _bulk_has_sid(bulk, {"DLOAD"}, dload):
                raise ValueError("找不到 DLOAD %s。请补充完整载荷链。" % dload)
            if not _bulk_has_sid(bulk, {"NLSTEP", "TSTEPNL"}, nlstep):
                duration = float(settings["duration"])
                increments = _positive_int(settings["increments"], "固定增量数")
                dt = float(settings["dt"])
                if duration <= 0 or dt <= 0:
                    raise ValueError("总时间和时间步长必须大于 0。")
                bulk.extend(
                    [
                        "NLSTEP,{sid},{duration}".format(sid=nlstep, duration=nas_real(duration)),
                        "+,GENERAL,25,,5",
                        "+,FIXED,%s" % increments,
                        "+,MECH,UPW,,.01",
                    ]
                )
        if nonlinear is not None and not _bulk_has_sid(
            bulk, {"NOLIN1", "NOLIN2", "NOLIN3", "NOLIN4"}, nonlinear
        ):
            raise ValueError(
                "NONLINEAR=%s，但模型中没有同 ID 的 NOLIN 卡；请清空 NONLINEAR ID 或补充对应卡片。"
                % nonlinear
            )
        if settings.get("lgdisp") and not any(is_lgdisp(line) for line in bulk):
            bulk.insert(0, "PARAM,LGDISP,1")
        if settings.get("lgdisp") and not any(
            card_name(block[0]) == "NLMOPTS" for block in _card_blocks(bulk)
        ):
            # Match the validated source dynamic model: finite displacement
            # plus large-strain/assumed-strain element formulation.
            insert_at = 1 if bulk and is_lgdisp(bulk[0]) else 0
            bulk[insert_at:insert_at] = [
                "NLMOPTS,LRGSTRN,1",
                "+,ASSM,ASSUMED",
            ]
        if settings.get("complete_nonlinear_properties", True):
            (bulk, added_pbarn1, added_pshln1, added_psldn1) = complete_nonlinear_property_cards(
                bulk
            )
        if not settings.get("physical_load_mode"):
            bulk, displacement_sid, displacement_summary = add_displacement_constraints(
                bulk, displacement_constraints, mpc_dependent_dofs, compact_ids
            )
            if displacement_sid is not None:
                effective_spc_ids.append(displacement_sid)
        spc, generated_spcadd = _add_constraint_union(
            bulk, "SPCADD", effective_spc_ids, compact_ids
        )
        mpc, generated_mpcadd = _add_constraint_union(bulk, "MPCADD", mpc_ids, compact_ids)
        output_requests, output_selection = _output_control_settings(settings)
        output_sets, output_case, output_summary = output_control_requests(
            output_requests, output_selection, output_set_allocator(case_lines, bulk)
        )
        header = (
            [
                "$ BDF Converter: modal -> nonlinear implicit transient.",
                "SOL 400",
                "CEND",
                "TITLE = BDF CONVERTER - NLTRAN",
                "ECHO = NONE",
                "MPC = %s" % mpc if mpc is not None else "",
                "LOADSET = %s" % loadset if loadset is not None else "",
            ]
            + output_sets
            + [
                "SUBCASE 1",
                "  STEP 1",
                "  ANALYSIS = NLTRAN",
                "  NLSTEP = %s" % nlstep,
                "  SPC = %s" % spc if spc is not None else "",
                "  DLOAD = %s" % dload,
                "  NONLINEAR = %s" % nonlinear if nonlinear is not None else "",
                "  VELOCITY(PLOT,SORT1,REAL) = ALL",
            ]
            + output_case
            + [
                "BEGIN BULK",
                *OUTPUT_PROFILES[profile],
                "PARAM,PRTMAXIM,YES",
            ]
        )
        header = [line for line in header if line]

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(header + bulk + ["ENDDATA", ""]))
    spc_report = ",".join(map(str, effective_spc_ids)) or "无"
    mpc_report = ",".join(map(str, mpc_ids)) or "无"
    if generated_spcadd is not None:
        spc_report += " -> SPCADD %s" % generated_spcadd
    if generated_mpcadd is not None:
        mpc_report += " -> MPCADD %s" % generated_mpcadd
    displacement_report = "; 新增位移约束=%s" % (
        ",".join(displacement_summary) if displacement_summary else "无"
    )
    output_report = (
        "  结果文件="
        + profile
        + "; 后处理输出=%s" % ("，".join(output_summary) if output_summary else "无")
    )
    return (
        "目标=%s; 保留SPC=%s; 保留MPC=%s; 自动补PBARN1=%s; "
        "自动补PSHLN1=%s; 自动补PSLDN1=%s; Bulk行数=%s%s%s%s"
    ) % (
        target,
        spc_report,
        mpc_report,
        added_pbarn1,
        added_pshln1,
        added_psldn1,
        len(bulk),
        displacement_report,
        physical_report,
        output_report,
    )


VIEW_EDGE_PATTERNS = {
    "CTRIA3": ((0, 1), (1, 2), (2, 0)),
    "CTRIA6": ((0, 1), (1, 2), (2, 0)),
    "CQUAD4": ((0, 1), (1, 2), (2, 3), (3, 0)),
    "CQUAD8": ((0, 1), (1, 2), (2, 3), (3, 0)),
    "CSHEAR": ((0, 1), (1, 2), (2, 3), (3, 0)),
    "CTETRA": ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)),
    "CPENTA": ((0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 3), (1, 4), (2, 5)),
    "CHEXA": (
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 0),
        (4, 5),
        (5, 6),
        (6, 7),
        (7, 4),
        (0, 4),
        (1, 5),
        (2, 6),
        (3, 7),
    ),
    "CPYRAM": ((0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4)),
}


VIEW_NODE_COUNTS = {
    "CTRIA3": 3,
    "CTRIA6": 3,
    "CQUAD4": 4,
    "CQUAD8": 4,
    "CSHEAR": 4,
    "CTETRA": 4,
    "CPENTA": 6,
    "CHEXA": 8,
    "CPYRAM": 5,
}


VIEW_PROPERTY_CARDS = {
    "PSHELL",
    "PCOMP",
    "PCOMPG",
    "PSHEAR",
    "PSOLID",
    "PLSOLID",
    "PLPLANE",
    "PPLANE",
    "PBAR",
    "PBARL",
    "PBEAM",
    "PBEAML",
    "PBEAM3",
    "PROD",
    "PTUBE",
    "PBUSH",
    "PBUSH1D",
    "PELAS",
    "PDAMP",
    "PVISC",
    "PGAP",
    "PFAST",
}


VIEW_ELEMENT_PROPERTY_CARDS = {
    "CTRIA3": {"PSHELL", "PCOMP", "PCOMPG", "PSHEAR"},
    "CTRIA6": {"PSHELL", "PCOMP", "PCOMPG", "PSHEAR"},
    "CQUAD4": {"PSHELL", "PCOMP", "PCOMPG", "PSHEAR"},
    "CQUAD8": {"PSHELL", "PCOMP", "PCOMPG", "PSHEAR"},
    "CSHEAR": {"PSHEAR"},
    "CTETRA": {"PSOLID", "PLSOLID", "PLPLANE", "PPLANE"},
    "CPENTA": {"PSOLID", "PLSOLID", "PLPLANE", "PPLANE"},
    "CHEXA": {"PSOLID", "PLSOLID", "PLPLANE", "PPLANE"},
    "CPYRAM": {"PSOLID", "PLSOLID", "PLPLANE", "PPLANE"},
    "CBAR": {"PBAR", "PBARL"},
    "CBEAM": {"PBEAM", "PBEAML", "PBEAM3"},
    "CROD": {"PROD"},
    "CTUBE": {"PTUBE"},
    "CBUSH": {"PBUSH", "PBUSH1D"},
    "CELAS1": {"PELAS"},
    "CDAMP1": {"PDAMP"},
}


def viewer_property_type(element_name, property_id, property_types):
    """Resolve a PID to the property family expected by an element card."""
    candidates = property_types.get(property_id, ())
    expected = VIEW_ELEMENT_PROPERTY_CARDS.get(element_name, set())
    for candidate in candidates:
        if candidate in expected:
            return candidate
    return candidates[0] if candidates else "PID"


def read_bdf_view_geometry(source):
    """Extract basic-coordinate nodes and unique display edges from a BDF."""
    _case, bulk = split_model(source.read_text(encoding="utf-8", errors="replace"))
    blocks = list(_card_blocks(bulk))
    frames, unsupported_frames = rectangular_coordinate_frames(bulk)
    property_types = {}
    for block in blocks:
        name = card_name(block[0])
        if name not in VIEW_PROPERTY_CARDS:
            continue
        fields = _block_data_fields(block)
        if fields and re.fullmatch(r"\d+", fields[0] or ""):
            property_types.setdefault(int(fields[0]), []).append(name)
    grids = {}
    grid_cd = {}
    local_grid_count = 0
    for block in blocks:
        if card_name(block[0]) != "GRID":
            continue
        fields = _block_data_fields(block)
        if len(fields) < 5 or not re.fullmatch(r"\d+", fields[0] or ""):
            continue
        try:
            grid = int(fields[0])
            cp = int(fields[1]) if fields[1] else 0
            cd = int(fields[5]) if len(fields) > 5 and fields[5] else 0
            local_xyz = tuple(nastran_number(value) for value in fields[2:5])
        except (ValueError, IndexError):
            continue
        if cp in unsupported_frames or cp not in frames:
            continue
        if cp != 0:
            local_grid_count += 1
        grids[grid] = coordinate_point_to_basic(frames, cp, local_xyz)
        grid_cd[grid] = cd
    if not grids:
        raise ValueError("源 BDF 中没有可显示的基本坐标系 GRID 节点。")

    edge_sets = {"solid": set(), "shell": set(), "line": set(), "rigid": set()}
    element_counts = {}
    display_elements = []
    missing_edge_count = 0

    def add_edge(left, right, group):
        nonlocal missing_edge_count
        if left == right:
            return
        if left not in grids or right not in grids:
            missing_edge_count += 1
            return
        edge_sets[group].add((left, right) if left < right else (right, left))

    for block in blocks:
        name = card_name(block[0])
        fields = _block_data_fields(block)
        nodes = []
        group = None
        property_id = None
        if name in VIEW_NODE_COUNTS:
            count = VIEW_NODE_COUNTS[name]
            candidates = fields[2 : 2 + count]
            if len(candidates) == count and all(
                re.fullmatch(r"\d+", value or "") for value in candidates
            ):
                nodes = [int(value) for value in candidates]
                group = "solid" if name in {"CTETRA", "CPENTA", "CHEXA", "CPYRAM"} else "shell"
                if len(fields) > 1 and re.fullmatch(r"\d+", fields[1] or ""):
                    property_id = int(fields[1])
                for first, second in VIEW_EDGE_PATTERNS[name]:
                    add_edge(nodes[first], nodes[second], group)
        elif name in {"CBAR", "CBEAM", "CROD", "CTUBE", "CBUSH"}:
            candidates = fields[2:4]
            if len(candidates) == 2 and all(
                re.fullmatch(r"\d+", value or "") for value in candidates
            ):
                nodes = [int(value) for value in candidates]
                group = "line"
                if len(fields) > 1 and re.fullmatch(r"\d+", fields[1] or ""):
                    property_id = int(fields[1])
                add_edge(nodes[0], nodes[1], group)
        elif name == "CONROD":
            candidates = fields[1:3]
            if len(candidates) == 2 and all(
                re.fullmatch(r"\d+", value or "") for value in candidates
            ):
                nodes = [int(value) for value in candidates]
                group = "line"
                add_edge(nodes[0], nodes[1], group)
        elif name in {"CELAS1", "CELAS2", "CDAMP1", "CDAMP2"}:
            candidates = (fields[2], fields[4]) if len(fields) > 4 else ("", "")
            if all(re.fullmatch(r"\d+", value or "") for value in candidates):
                nodes = [int(value) for value in candidates]
                group = "line"
                if name in {"CELAS1", "CDAMP1"} and re.fullmatch(r"\d+", fields[1] or ""):
                    property_id = int(fields[1])
                add_edge(nodes[0], nodes[1], group)
        elif name == "RBE2" and len(fields) > 3 and re.fullmatch(r"\d+", fields[1] or ""):
            independent = int(fields[1])
            nodes = [independent]
            for value in fields[3:]:
                if re.fullmatch(r"\d+", value or ""):
                    dependent = int(value)
                    nodes.append(dependent)
                    add_edge(independent, dependent, "rigid")
            group = "rigid"
        if group and nodes:
            element_counts[name] = element_counts.get(name, 0) + 1
            if fields and re.fullmatch(r"\d+", fields[0] or ""):
                if property_id is not None:
                    property_type = viewer_property_type(name, property_id, property_types)
                    part_key = "PID:%s" % property_id
                else:
                    property_type = name
                    part_key = "DIRECT:%s" % name
                display_elements.append(
                    {
                        "id": int(fields[0]),
                        "type": name,
                        "group": group,
                        "nodes": tuple(nodes),
                        "property_id": property_id,
                        "property_type": property_type,
                        "part_key": part_key,
                    }
                )

    if not any(edge_sets.values()):
        raise ValueError(
            "未识别到可显示的有限元连接；当前查看器支持常用壳、实体、杆、弹簧、CBUSH和RBE2。"
        )
    minimum = [min(point[index] for point in grids.values()) for index in range(3)]
    maximum = [max(point[index] for point in grids.values()) for index in range(3)]
    center = tuple((minimum[index] + maximum[index]) * 0.5 for index in range(3))
    span = max(maximum[index] - minimum[index] for index in range(3)) or 1.0
    normalized = {
        grid: tuple((value - center[index]) / span for index, value in enumerate(point))
        for grid, point in grids.items()
    }
    display_coordinate_frames = {
        cid: {
            "origin": tuple(
                (value - center[index]) / span for index, value in enumerate(frame["origin"])
            ),
            "axes": frame["axes"],
        }
        for cid, frame in frames.items()
        if cid != 0
    }
    edges = []
    for group in ("solid", "shell", "line", "rigid"):
        edges.extend((left, right, group) for left, right in sorted(edge_sets[group]))
    part_members = {}
    for element in display_elements:
        part_members.setdefault(element["part_key"], []).append(element)
    parts = []
    for key, members in part_members.items():
        first = members[0]
        property_id = first["property_id"]
        if property_id is None:
            label = first["property_type"]
            sort_key = (1, first["property_type"], 0)
        else:
            label = "%s %s" % (first["property_type"], property_id)
            sort_key = (0, first["property_type"], property_id)
        parts.append(
            {
                "key": key,
                "label": label,
                "element_count": len(members),
                "node_ids": tuple(
                    sorted({node for item in members for node in item["nodes"] if node in grids})
                ),
                "sort_key": sort_key,
            }
        )
    parts.sort(key=lambda item: item["sort_key"])
    return {
        "points": normalized,
        "grid_cd": grid_cd,
        "edges": edges,
        "grid_count": len(grids),
        "local_grid_count": local_grid_count,
        "missing_edge_count": missing_edge_count,
        "element_counts": element_counts,
        "elements": display_elements,
        "parts": parts,
        "coordinate_frames": frames,
        "display_coordinate_frames": display_coordinate_frames,
        "edge_counts": {group: len(values) for group, values in edge_sets.items()},
        "bounds": (tuple(minimum), tuple(maximum)),
    }
