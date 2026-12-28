"""Language templates, MCP model plans, solver execution and engineering checks."""

import json
import math
import re
import tempfile
from pathlib import Path

from . import config
from .nastran_cases import prepare, series, solve
from .nastran_create import create, integer, positive

HELP = """根据用户描述创建并分析有限元模型。仅 execute=true 时提交本机求解器。
简单中文可传 description，例如 钢制悬臂梁，长度1000mm，矩形截面50×30mm，20个单元，末端向下1000N。
模板钢材 E=210000 MPa，ν=0.3，ρ=7.85e-9 吨/mm³，矩形为宽×高，向下为 -Z。
复杂描述请由客户端提取 model 和 options，缺参数先询问。使用一致单位。
model 选 beam:{length,width,height,n} 或 rod:{length,area,n} 或 solid:{length,width,height,nx,ny,nz,element:CHEXA|CTETRA|CPENTA}
或 plate:{length,width,nx,ny} 加顶层 thickness。以上均加顶层 material:{E,nu,rho}，X=0固定，X优先编号。
也可用 oscillator:{mass,k,c可选} 或 assembly:{nodes,materials,properties,elements,constraints}。
nodes 行 [id,x,y,z]，materials 行 [id,E,nu,rho]，properties 行 [PBAR,pid,mid,width,height]、[PROD,pid,mid,area]、
[PSHELL,pid,mid,t] 或 [PSOLID,pid,mid]。elements 行 [类型,eid,pid,节点号...]，支持 CBAR(末尾加方向向量三分量)、
CROD、CTRIA3、CQUAD4、CHEXA、CTETRA、CPENTA，另支持 [CONM2,eid,grid,mass]、[CELAS2或CDAMP2,eid,k或c,g1,c1,g2,c2]，
接地用0,0。constraints 行 [自由度数字,节点号...]。
options 默认模态，静力用 {"target":"Static","loads":[["FORCE",21,0,0,-1000]]}，支持 FORCE/MOMENT 全局分量。
Modal 与 Dynamic 参数见 examples/bdf_cases。返回峰值、频率和报告路径。"""


def describe(text):
    """Fully match supported requests so no trailing engineering conditions disappear."""
    if re.search(r"\d\s*[,，。；;]\s*\d", text):
        raise ValueError("请使用小数点并省略千位分隔符")
    s = re.sub(r"[\s,，。；;]", "", text)
    num = r"(\d+(?:\.\d+)?)"
    end = r"(\d+)个单元"
    material = dict(E=210000, nu=0.3, rho=7.85e-9)
    for kind, title, section, force in [
        ("beam", "钢(?:制|质)?悬臂梁", "矩形截面" + num + "[xX×*]" + num + "mm", "向下"),
        ("rod", "钢(?:制|质)?(?:轴向)?杆", "(?:截面)?面积" + num + "mm[²2]", "(?:轴向)?拉力"),
    ]:
        match = re.fullmatch(
            title
            + "长(?:度)?"
            + num
            + "mm"
            + section
            + end
            + "(?:末端|自由端)"
            + force
            + num
            + "N(?:静力分析)?",
            s,
        )
        if match:
            length, *dims, n, f = match.groups()
            p = dict(length=float(length), n=int(n))
            if kind == "beam":
                p.update(width=float(dims[0]), height=float(dims[1]))
                vector = [0, 0, -positive(float(f))]
            else:
                p.update(area=float(dims[0]))
                vector = [positive(float(f)), 0, 0]
            node = p["n"] + 1
            return (
                {kind: p, "material": material},
                dict(target="Static", loads=[["FORCE", node, *vector]]),
                node,
            )
    match = re.fullmatch(
        "弹簧质量系统质量" + num + "kg刚度" + num + "N/mm(?:求固有频率|模态分析)", s
    )
    if match:
        return dict(oscillator=dict(mass=float(match[1]) / 1000, k=float(match[2]))), None, 1
    raise ValueError(
        "描述不符合模板，请将工程条件整理为 model 和 options，确认材料、单位、载荷及约束。"
    )


def reference(model, opts):
    if "oscillator" in model and (opts or {}).get("target", "Modal") == "Modal":
        p = model["oscillator"]
        return "sqrt(k/m)/(2*pi), undamped", math.sqrt(p["k"] / p["mass"]) / (2 * math.pi)
    if (opts or {}).get("target") != "Static" or len(opts["loads"]) != 1:
        return
    kind, n, x, y, z = opts["loads"][0]
    p = model.get("beam") or model.get("rod")
    if not p or kind != "FORCE" or n != p["n"] + 1:
        return
    length, e = p["length"], model["material"]["E"]
    if "rod" in model and not (y or z):
        return "PL/EA", abs(x) * length / (e * p["area"])
    if "beam" in model and not (x or y):
        inertia = p["width"] * p["height"] ** 3 / 12
        return "PL^3/(3EI)", abs(z) * length**3 / (3 * e * inertia)


def analyze(result, model, options):
    tables = []
    for key, table in series(result or {}):
        row = {k: v for k, v in table.items() if k != "history"}
        if key == "modes":
            row["frequencies"] = [r.get("frequency") for r in table["history"]]
        tables.append(dict(row, kind=key))
    modal = (options or {}).get("target", "Modal") == "Modal"
    main = next((t for t in tables if t["kind"] == ("modes" if modal else "displacements")), None)
    info = dict(tables=tables, notes=(result or {}).get("notes", []))
    value = (main["frequencies"][0] if modal else main["max_translation"]) if main else None
    info["complete"] = value is not None and math.isfinite(value)
    check = reference(model, options)
    if check and info["complete"]:
        formula, expected = check
        info["check"] = dict(
            formula=formula,
            expected=expected,
            actual=value,
            relative_error=abs(value - expected) / expected,
        )
        if info["check"]["relative_error"] > 0.01:
            info["notes"].append("与解析解偏差超过 1%，请复核边界条件、单位和离散误差。")
    if modal:
        info["notes"].append("振型幅值为归一化结果，频率单位为所用时间单位的倒数。")
    if "solid" in model or "assembly" in model:
        info["notes"].append("请加密网格核对收敛性，集中载荷附近的峰值应力可能对网格敏感。")
    return info


def workflow(
    model=None, options=None, description=None, node=None, execute=False, root=None, exe=None
):
    if type(execute) is not bool:
        raise TypeError("execute must be boolean")
    if description is not None:
        if model is not None or options is not None:
            raise ValueError("Use description or model/options")
        model, options, tip = describe(description)
        if node is None:
            node = tip
    if node is not None:
        integer(node)
    root = root or Path.home() / "CAE-Lanes" / "jobs"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.bdf"
        create(model, path, options)
        data = path.read_bytes()
        if node is not None and not re.search(
            rb"^GRID," + str(node).encode() + rb",", data, re.MULTILINE
        ):
            raise ValueError(f"Unknown monitoring GRID {node}")
        folder = prepare(data, root, "generated")
    plan = dict(model=model, options=options, node=node, description=description)
    (folder / "request.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    response = dict(folder=str(folder), bdf=str(folder / "model.bdf"), verdict="ready", node=node)
    if description:
        response.update(model=model, options=options, units="mm N s tonne")
    if execute:
        state, result, report = solve(folder, exe or config.NASTRAN_EXE, node)
        analysis = analyze(result, model, options)
        if state["verdict"] != "ok":
            analysis["complete"] = False
        response.update(
            verdict=state["verdict"], analysis=analysis, report=str(folder / "report.txt")
        )
        if not analysis["complete"]:
            response["diagnostic"] = report[-1600:]
        (folder / "analysis.json").write_text(
            json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return response
