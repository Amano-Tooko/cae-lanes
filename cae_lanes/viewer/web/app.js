"use strict";
let frameId,
  en = false,
  nameKey = "beam",
  report,
  params,
  data,
  current,
  index = 0,
  selected,
  phase = 1,
  running = false,
  version = 0;
const t = (s) => s.split("|")[+en] ?? s,
  fmt = (x) => (x == null ? "—" : Number(x.toPrecision(7)).toString()),
  pct = (x) => (x == null ? "—" : (100 * x).toFixed(4) + "%"),
  pairs = (a) =>
    "<dl>" +
    a.map(([k, v]) => "<dt>" + t(k) + "</dt><dd>" + v + "</dd>").join("") +
    "</dl>";
const names = {
  beam: "悬臂梁 · 1 N|Cantilever · 1 N",
  plate: "开孔板 · 拉伸|Plate with hole",
  linear: "悬臂梁 · 100 N 线性|Beam · 100 N linear",
  nl: "悬臂梁 · 100 N 非线性|Beam · 100 N NLGEOM",
};
const fields = [
  "|U|",
  "U1",
  "U2",
  "U3",
  "S11",
  "S22",
  "S33",
  "S12",
  "S13",
  "S23",
  "von Mises",
];
const pending = new Map(),
  cache = new Map();
async function packet(k, b) {
  const p = pending.get(k);
  try {
    const stream = new Blob([Uint8Array.from(atob(b), (c) => c.charCodeAt(0))])
      .stream()
      .pipeThrough(new DecompressionStream("gzip"));
    const obj = await new Response(stream).json();
    if (cache.size >= 3) cache.delete(cache.keys().next().value);
    cache.set(k, obj);
    p.resolve(obj);
  } catch (e) {
    p.reject(e);
  }
}
function load(k) {
  if (cache.has(k)) return Promise.resolve(cache.get(k));
  if (pending.has(k)) return pending.get(k).promise;
  const script = document.createElement("script"),
    entry = {};
  entry.promise = new Promise((resolve, reject) => {
    Object.assign(entry, { resolve, reject });
    script.onerror = () => reject(Error(k));
    script.src = k + ".js?v=0.7.0";
  }).finally(() => {
    script.remove();
    pending.delete(k);
  });
  pending.set(k, entry);
  document.head.append(script);
  return entry.promise;
}
const isStudy = () => rows.length > 1,
  unit = () => (field < 4 ? "mm" : "MPa"),
  key = () => nameKey + index;
function labels() {
  $("responseGuide").href = "?guide=responses&lang=" + (en ? "en" : "zh");
  community.translate();
  document.documentElement.lang = en ? "en" : "zh";
  document
    .querySelectorAll("[data-t]")
    .forEach((e) => (e.textContent = t(e.dataset.t)));
  $("case").innerHTML = Object.keys(cases)
    .map(
      (k) =>
        '<option value="' +
        k +
        '">' +
        (names[k]
          ? t(names[k])
          : t("本地求解|Local study") +
            " · " +
            (cases[k].plate ? "CPS6" : "C3D8I") +
            " · " +
            k.slice(3, 9)) +
        "</option>",
    )
    .join("");
  $("case").value = nameKey;
  $("lang").textContent = en ? "中" : "EN";
}
function switchCase(k, initial) {
  $("beamEntry").classList.toggle("active", k === "beam");
  $("plateEntry").classList.toggle("active", k === "plate");
  $("tour").disabled = !["beam", "plate"].includes(k);
  $("guide").href = en
    ? "https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.en.md"
    : "https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.md";

  $("tip").hidden = true;
  meshReady = false;
  mesh = null;
  current = null;
  selected = null;
  nameKey = k;
  report = cases[k];
  params = report.plate || report.initial;
  plate = !!report.plate;
  rows = report.levels.map((r) => (plate ? { ...r, ...r.ccx } : r));
  $("wire").checked = !plate;
  $("marks").checked = $("bc").checked = true;
  full = $("full").checked = false;
  $("sym").hidden = $("rim").hidden = !plate;
  field = plate ? 4 : 0;
  $("field").innerHTML = fields
    .slice(0, plate ? 11 : 4)
    .map((x) => "<option>" + x + "</option>")
    .join("");
  $("field").selectedIndex = field;
  mode = $("mode").selectedIndex = plate ? 0 : 2;
  const factor = plate
    ? 100
    : Math.max(
        1,
        Math.round((params.length * 0.22) / Math.abs(rows.at(-1).tip_mean_mm)),
      );
  $("slider").max = factor * 3;
  $("factor").value = $("slider").value = factor;
  $("level").max = rows.length - 1;
  $("level").disabled = !isStudy();
  $("metric").selectedIndex = 0;
  labels();
  return go(initial ?? rows.length - 1, true);
}
function stop() {
  cancelAnimationFrame(frameId);
  running = false;
  phase = 1;
  $("play").textContent = "▶";
}
async function go(i, reset = false) {
  if (!Number.isInteger(i) || !rows[i]) return false;
  document.body.dataset.ready = "";
  $("right").inert = $("tree").inert = $("export").disabled = true;
  const ticket = ++version,
    k = nameKey + i;
  $("busy").textContent =
    t("读取计算场…|Loading fields…") + " · " + (i + 1) + " / " + rows.length;
  $("level").value = i;
  stop();
  $("probe").textContent = "";
  $("num").value = "";
  $("stats").textContent =
    $("status").textContent =
    $("tree").textContent =
    $("note").textContent =
      "";
  $("chart")
    .getContext("2d")
    .clearRect(0, 0, $("chart").width, $("chart").height);
  chartPoints = [];
  $("tip").hidden = true;
  $("stage").querySelector("nav").inert = true;
  $("play").disabled = $("edit").disabled = true;
  try {
    const obj = await load(k);
    if (ticket !== version) return;
    $("right").inert = $("tree").inert = $("export").disabled = false;
    $("stage").querySelector("nav").inert = false;
    $("play").disabled = $("edit").disabled = false;
    index = i;
    data = obj;
    current = rows[i];
    selected = null;
    geometry(data);
    refresh();
    if (reset || !center || !meshReady)
      fit(plate ? [0, Math.PI / 2] : [0.59, 0.47]);
    else draw();
    $("busy").textContent = "";
    meshReady = true;
    document.body.dataset.ready = k;
    community.loaded(i);
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
      $("levelText").animate(
        [{ opacity: 0.3, color: "#ed9842" }, { opacity: 1 }],
        260,
      );
    return true;
  } catch (e) {
    if (ticket === version) $("busy").textContent = String(e);
    console.error(e);
  }
}
const metric = (r) => (plate ? r.kt_gross : r.tip_mean_mm),
  ref = () => (plate ? report.finite_gross : current.theory_mm);
const tol = () => report.tolerance || report.change_tolerance;
const converged = (i) =>
  i >= 2 && rows[i].change <= tol() && rows[i - 1].change <= tol();
const level = (r) => (plate ? r.arc : r.elements);
function refresh() {
  if (!current) return;
  const r = current,
    p = params;
  $("solver").textContent = "CalculiX " + (plate ? "CPS6" : r.ccx + " · C3D8I");
  $("status").className = report.passed ? "good" : "warn";
  $("status").textContent =
    t("● 已完成 · |● Solved · ") +
    (report.passed
      ? t("验收通过|Passed")
      : t("未通过 · 仅诊断|Failed · Diagnostic only")) +
    (isStudy() ? t("（全序列）| (series)") : t("（平衡与约束）| (BC / RF)"));
  $("levelText").textContent = index + 1 + " / " + rows.length;
  $("source").textContent =
    field < 4
      ? t("节点位移 · 未缩放|Nodal displacement · unscaled")
      : t(
          "厚度加权 → 外推 → 节点平均|Thickness weighted → extrapolated → nodal mean",
        );
  $("lo").value = min.v;
  $("hi").value = max.v;
  low = min.v;
  high = max.v;
  $("tree").innerHTML = [
    [
      "◇",
      "几何|Geometry",
      [p.length, p.width, p.height || p.thickness].join(" × ") +
        " mm" +
        (plate ? " · Ø" + p.diameter : ""),
    ],
    ["◈", "材料|Material", "E " + p.young / 1000 + " GPa · ν " + p.poisson],
    [
      "⊞",
      "网格|Mesh",
      plate ? "CPS6 · " + r.arc : "C3D8I · " + r.mesh.join(" × "),
    ],
    [
      "↧",
      "载荷与约束|Loads & supports",
      plate
        ? "X/Y " + t("对称|sym.") + " · " + p.traction + " MPa"
        : t("固支|Fixed") + " · −Z " + p.load + " N",
    ],
    ["◩", "求解结果|Results", fields[field] + " · " + unit()],
    [
      "⌁",
      "收敛分析|Convergence",
      isStudy() ? t("连续两级|Two steps") + " ≤ " + pct(tol()) : "—",
    ],
    ["✓", "数值验收|Verification", report.passed ? "PASS" : "FAIL"],
  ]
    .map(
      ([ic, l, s], i) =>
        '<button data-i="' +
        i +
        '" class="' +
        (i === 4 ? "active" : "") +
        '"><em>' +
        ic +
        "</em>" +
        t(l) +
        "<small>" +
        s +
        "</small></button>",
    )
    .join("");
  $("note").innerHTML = plate
    ? t(
        "平面应力 · 统计按 ¼ 模型。孔顶 S11 除以毛截面应力。Kirsch 无限板为 3，有限宽修正已从净截面换算。|Plane stress · quarter counts. Crown S11 / gross stress. Kirsch = 3. Finite fit converted from net.",
      )
    : t(
        "端面等分恒向载荷。小斜率梁理论仅作参考。未校核屈服，100 N 仅用于数值对照。|Equal fixed-direction tip forces. Small-slope reference. Yield unchecked. 100 N benchmark only.",
      );
  if (report.width_control) {
    const w = report.width_control;
    $("note").innerHTML +=
      "<p><b>" +
      t("板宽效应 · 同级毛截面 Kt|Width effect · matched gross Kt") +
      "</b></p>" +
      pairs(
        rows
          .filter((r) => w.gross_by_arc[r.arc])
          .map((r) => [
            r.arc + "",
            fmt(r.kt_gross) + " / " + fmt(w.gross_by_arc[r.arc]),
          ]),
      ) +
      t(
        "左 / 右为 W = 100 / 400 mm，L/W = 3。宽板仅汇总。|W = 100 / 400 mm, L/W = 3. Wide case summary only.",
      );
  }
  $("stats").innerHTML = pairs([
    [
      "节点 / 单元|Nodes / cells",
      r.nodes.toLocaleString("en") + " / " + r.elements.toLocaleString("en"),
    ],
    ...(plate
      ? [
          ["孔顶 S11|Crown S11", fmt(r.crown_s11_MPa) + " MPa"],
          [
            "Kt 毛 / 净|Kt gross / net",
            fmt(r.kt_gross) + " / " + fmt(r.kt_net),
          ],
          ["有限宽 · 毛|Finite · gross", fmt(ref())],
          ["RF1 · ¼", fmt(r.reaction_x_N) + " N"],
        ]
      : [
          ["端均 U3|Mean tip U3", fmt(r.tip_mean_mm) + " mm"],
          ["Euler–Bernoulli", fmt(ref()) + " mm"],
          ["RF3", fmt(r.root_rf3_N) + " N"],
        ]),
    ["参考偏差|Ref. error", pct(plate ? r.finite_error : r.theory_error)],
    ["相邻变化|Change", pct(r.change)],
    [
      "当前收敛|Convergence",
      index < 2
        ? t("级数不足|Too few levels")
        : converged(index)
          ? t("通过|Pass")
          : t("未通过|Fail"),
    ],
  ]);
  $("instructions").textContent =
    (names[nameKey]
      ? t("预计算回放 · 新求解需本地安装|Precomputed replay · Install to solve")
      : t("本机计算|Local solve")) +
    "　/　" +
    t(
      "拖动旋转 · 右键平移 · 滚轮缩放 · 单击查询|Drag orbit · Right pan · Wheel zoom · Click probe",
    ) +
    "　/　" +
    t("静力缩放演示，非瞬态|Static scaling, no time history");
  if (!selected)
    $("probe").textContent = t("单击模型或输入编号|Pick a face or enter ID");
  chart();
}
function modal(html) {
  $("detail").innerHTML = html;
  $("modal").showModal();
}
$("close").onclick = () => $("modal").close();
function checkHTML() {
  return (
    "<h2>" +
    t("数值验收|Verification") +
    " · " +
    (report.passed
      ? isStudy()
        ? "PASS"
        : t(
            "平衡与约束通过，未评估网格收敛|BC and reaction checks passed, convergence untested",
          )
      : t(
          "未通过 · 仅供诊断，禁止交付|FAIL · Diagnostic only, delivery blocked",
        )) +
    "</h2>" +
    pairs(Object.entries(report.checks).map(([k, v]) => [k, v ? "✓" : "✗"])) +
    "<p>" +
    t(
      "复核原始 DAT 表，云图平滑不参与验收。|Raw DAT rechecked. Display smoothing excluded.",
    ) +
    "</p>" +
    (plate
      ? "<p>q = d/W = " +
        fmt(params.diameter / params.width) +
        " · Kt(net) = 3 − 3.14q + 3.667q² − 1.527q³ · Kt(gross) = Kt(net)/(1−q) · Kirsch ∞ = 3</p>"
      : "") +
    "<pre>" +
    JSON.stringify(report, null, 2) +
    "</pre>"
  );
}
$("tree").onclick = (e) => {
  const i = Number(e.target.closest("button")?.dataset.i);
  if (i === 6) return modal(checkHTML());
  if (i === 5) {
    modal(
      "<h2>" +
        t("网格收敛|Mesh convergence") +
        '</h2><canvas id="analysis"></canvas><p>' +
        t(
          "同一提取位置 · 相邻变化 = abs(本级 − 上级) / abs(本级) · 最后两次均须达标|Same location · abs(current − previous) / abs(current) · both final changes must pass",
        ) +
        '</p><div id="table"></div>',
    );
    chart($("analysis"), true);
    $("table").innerHTML = rows
      .map(
        (r, j) =>
          '<button class="studyRow ' +
          (j === index ? "active" : "") +
          '" data-j="' +
          j +
          '">' +
          level(r) +
          "　" +
          (plate ? "Kt " : "U3 ") +
          fmt(metric(r)) +
          "　Δ " +
          pct(r.change) +
          "　" +
          (converged(j) ? "✓" : j < 2 ? "—" : "×") +
          "</button>",
      )
      .join("");
    $("table").onclick = (e) => {
      if (e.target.dataset.j) {
        $("modal").close();
        go(+e.target.dataset.j);
      }
    };
    return;
  }
  if (i === 4) {
    $("field").focus();
    return;
  }
  if (i === 3) {
    $("bc").checked = !$("bc").checked;
    draw();
    return;
  }
  if (i === 2) {
    $("wire").checked = !$("wire").checked;
    draw();
    return;
  }
  modal(
    "<h2>" +
      t("模型参数|Model parameters") +
      "</h2>" +
      pairs(Object.entries(params)) +
      $("note").innerHTML,
  );
};
function selectNode(n, f) {
  if (!mesh) return;
  selected = { n, f };
  draw();
  $("num").value = $("kind").selectedIndex && f ? f.id : n[0];
  $("probe").innerHTML =
    "<b>N " +
    n[0] +
    (f ? "　E " + f.id : "") +
    "</b>" +
    pairs([
      ["XYZ", n.slice(1, 4).map(fmt).join(", ")],
      ["U mag · mm", fmt(Math.hypot(...n.slice(4, 7)))],
      ...(plate ? [["von Mises · MPa", fmt(mises(n))]] : []),
      ...n
        .slice(4)
        .map((v, i) => [fields[i + 1] + (i < 3 ? " mm" : " MPa"), fmt(v)]),
    ]) +
    (f
      ? "<p>" +
        t("连接|Connectivity") +
        " · " +
        (plate ? data.faces[f.fi].slice(1) : data.cells[f.id - 1]).join(", ") +
        "</p>"
      : "") +
    (plate && f
      ? '<button id="ip">' +
        t("积分点与单元平均|IPs and element mean") +
        "</button>"
      : "");
  if ($("ip"))
    $("ip").onclick = async () => {
      const button = $("ip");
      button.disabled = true;
      button.textContent = t("读取积分点…|Loading IPs…");
      try {
        const requestVersion = version,
          probe = selected;
        const k = key(),
          ip = (await load(k + "ip"))[f.fi];
        if (key() !== k || requestVersion !== version || probe !== selected)
          return;
        const list = ip.map((a) =>
          reflect([0, 0, 0, 0, 0, 0, 0, ...a], f.x, f.y).slice(7),
        );
        const plane = [0, 1, 2].map((j) =>
          list[j].map(
            (v, i) => (5 * v + 8 * list[j + 3][i] + 5 * list[j + 6][i]) / 18,
          ),
        );
        const mean = list[0].map(
          (_, i) =>
            list.reduce((s, v, j) => s + v[i] * (j >= 3 && j < 6 ? 8 : 5), 0) /
            54,
        );
        modal(
          "<h2>E " +
            f.id +
            " · MPa</h2><pre>IP    S11    S22    S33    S12    S13    S23\n" +
            list
              .map((v, j) => j + 1 + "   " + v.map(fmt).join("  "))
              .join("\n") +
            "</pre><p>" +
            t(
              "单元积分点加权平均（厚度 5:8:5）|Element IP mean (5:8:5 through thickness)",
            ) +
            "</p>" +
            mean.map(fmt).join(", ") +
            "<p>" +
            t(
              "外推至单元角点，未做节点平均|Extrapolated corners before nodal averaging",
            ) +
            "</p><pre>" +
            plane
              .map(
                (v, j) =>
                  "N " +
                  data.faces[f.fi][j + 1] +
                  "  " +
                  v.map((x, i) => fmt(2 * x - mean[i])).join("  "),
              )
              .join("\n") +
            "</pre>",
        );
      } catch (e) {
        if (button.isConnected) button.title = String(e);
      } finally {
        button.disabled = false;
        button.textContent = t("积分点与单元平均|IPs and element mean");
      }
    };
  $("probe").scrollIntoView({ block: "nearest" });
}
$("find").onsubmit = (e) => {
  e.preventDefault();
  const id = +$("num").value,
    cell = $("kind").selectedIndex;
  const f = mesh.faces.find((f) =>
    cell ? f.id === id : f.ids.some((i) => mesh.points[i][0] === id),
  );
  selected = null;
  draw();
  const n = cell
    ? f
      ? mesh.points[f.ids[0]]
      : null
    : data.nodes.find((n) => n[0] === id);
  if (n) selectNode(n, f);
  else if (cell && !plate && data.cells[id - 1])
    $("probe").textContent = "E " + id + " · " + data.cells[id - 1].join(", ");
  else $("probe").textContent = t("编号不存在|Unknown ID");
};
function ctx(c, w, h, d) {
  c.width = w * d;
  c.height = h * d;
  const g = c.getContext("2d");
  g.scale(d, d);
  g.font = "12px Segoe UI, Microsoft Yahei, sans-serif";
  g.lineWidth = 1.3;
  return g;
}
function overlay(w, h, d, light) {
  const g = ctx($("hud"), w, h, d),
    ink = light ? "#193047" : "#e2edf9",
    muted = light ? "#44617b" : "#9aafc5";
  function line(x, y, a, b, c) {
    g.strokeStyle = c;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(a, b);
    g.stroke();
  }
  function label(x, y, s, c = ink) {
    g.fillStyle = c;
    g.fillText(s, x, y);
  }
  function dotAt(n, s, c, dy) {
    const [x, y] = project(n);
    if (x < 0 || x > w || y < 0 || y > h) return;
    const q = Math.min(w - g.measureText(s).width - 20, Math.max(12, x + 14)),
      r = Math.min(h - 22, Math.max(80, y + dy));
    line(x, y, q, r, c);
    g.fillStyle = c;
    g.beginPath();
    g.arc(x, y, 3, 0, 7);
    g.fill();
    g.fillStyle = light ? "#ffffffed" : "#101d2fee";
    g.fillRect(q - 4, r - 13, g.measureText(s).width + 9, 20);
    label(q, r + 1, s);
  }
  const hh = Math.min(208, h * 0.36),
    top = (h - hh) / 2;
  if (mode !== 3 && w < 660 && h >= 350) {
    // Leave the vertical edges clear for the support and load labels.
    const left = 30, width = w - 60, y = h > 430 ? 108 : 82;
    g.fillStyle = light ? "#ffffffe0" : "#101822dd";
    g.fillRect(8, y - 24, w - 16, 54);
    const gradient = g.createLinearGradient(left, 0, left + width, 0);
    colors.forEach((c, i) => gradient.addColorStop(i / 5, "#" + c));
    g.fillStyle = high === low ? "#" + colors[0] : gradient;
    g.fillRect(left, y, width, 7);
    label(left, y - 9, fields[field] + " · " + unit());
    if (low > min.v || high < max.v)
      label(w - 95, y - 9, t("范围截断|Clipped"), "#eb9145");
    const ticks = w < 450 ? 3 : 5;
    g.textAlign = "center";
    for (let i = 0; i <= ticks; i++)
      label(left + width * i / ticks, y + 23,
        Number((low + (high - low) * i / ticks).toPrecision(4)), muted);
    g.textAlign = "left";
  } else if (mode !== 3) {
    g.fillStyle = light ? "#ffffffe0" : "#101822dd";
    g.fillRect(12, top - 33, 97, hh + 48);
    if (low > min.v || high < max.v)
      label(17, top + hh + 30, t("范围截断|Clipped"), "#eb9145");
    const grad = g.createLinearGradient(0, top + hh, 0, top);
    colors.forEach((c, i) => grad.addColorStop(i / 5, "#" + c));
    g.fillStyle = high === low ? "#" + colors[0] : grad;
    g.fillRect(20, top, 10, hh);
    label(19, top - 15, fields[field] + " · " + unit());
    for (let i = 0; i <= 5; i++)
      label(
        36,
        top + (hh * i) / 5 + 4,
        Number((high + ((low - high) * i) / 5).toPrecision(4)),
        muted,
      );
  }
  for (let i = 0; i < 3; i++) {
    const x = 54 + cam[0][i] * 29,
      y = h - 50 - cam[1][i] * 29,
      c = ["#f36b62", "#47ba84", "#529bfe"][i];
    line(54, h - 50, x, y, c);
    label(x + 2, y - 2, "XYZ"[i], c);
  }
  if ($("bc").checked) {
    const p = params;
    function arrow(a, b, c) {
      const [x, y] = project(a),
        [u, v] = project(b),
        ang = Math.atan2(v - y, u - x);
      line(x, y, u, v, c);
      for (let s of [-0.48, 0.48])
        line(u, v, u - 8 * Math.cos(ang + s), v - 8 * Math.sin(ang + s), c);
    }
    const point = (x, y, z) => [0, x, y, z, 0, 0, 0];
    if (plate) {
      for (let s of full ? [1, -1] : [1])
        for (let j = 1; j <= 5; j++) {
          const y = (p.width * j) / 12;
          for (const m of full ? [1, -1] : [1])
            arrow(
              point((s * p.length) / 2, y * m, 0),
              point(s * p.length * 0.526, y * m, 0),
              "#f28d44",
            );
        }
      if (!full) {
        for (const [a, b, l] of [
          [point(0, p.diameter / 2, 0), point(0, p.width / 2, 0), "U1=0"],
          [point(p.diameter / 2, 0, 0), point(p.length / 2, 0, 0), "U2=0"],
        ]) {
          const [x, y] = project(a),
            [u, v] = project(b);
          line(x, y, u, v, "#20b6ae");
          label((x + u) / 2 - 20, (y + v) / 2 + 16, l);
        }
      }
    } else {
      const a = data.nodes.at(-1),
        b = a.slice();
      b[3] += p.length * 0.08;
      arrow(b, a, "#ff9552");
      const [x, y] = project(b);
      label(x - 15, y - 6, p.load + " N", "#f28d44");
      const [u, v] = project(data.nodes[0]);
      line(u, v - 16, u, v + 16, "#2fc6ac");
      for (let j = -14; j <= 16; j += 5)
        line(u - 7, v + j + 5, u, v + j, "#2fc6ac");
      label(u - 19, v - 23, t("固支|Fixed"), muted);
    }
  }
  if ($("marks").checked && mode !== 3) {
    dotAt(min.n, "N MIN  " + fmt(min.v), "#5996ff", 42);
    dotAt(max.n, "N MAX  " + fmt(max.v), "#fa765a", 38);
  }
  if (selected)
    dotAt(
      selected.n,
      "N" + selected.n[0] + "  " + fmt(scalar(selected.n)),
      ink,
      -42,
    );
  g.fillStyle = light ? "#ffffffdd" : "#101822cc";
  g.fillRect(w - 290, h - 49, 285, 45);
  g.textAlign = "right";
  label(
    w - 15,
    h - 32,
    (plate
      ? (full ? "4 × ¼" : "¼") + " · CPS6 · " + params.traction + " MPa"
      : "C3D8I · " +
        params.load +
        " N · " +
        (nameKey === "nl" ? "NLGEOM" : "Linear")) +
      "   /   " +
      current.elements +
      " E",
  );
  label(
    w - 15,
    h - 12,
    t("静力变形演示|Static deformation") +
      " × " +
      Number(scale.toFixed(2)) +
      "   ·   " +
      (field < 4
        ? t("节点值|Nodal")
        : t("外推节点平均|Extrapolated nodal mean")),
    muted,
  );
}
let chartPoints = [];
function chart(target = $("chart"), hd = false) {
  if (!current) return;
  const w = hd ? (target.id === "analysis" ? 600 : 900) : target.clientWidth,
    h = hd ? 240 : target.clientHeight;
  if (!w || !h) return;
  const g = ctx(target, w, h, hd ? 2 : devicePixelRatio),
    light = hd || document.body.classList.contains("light"),
    ink = light ? "#3b536b" : "#a4b7cc",
    accent = light ? "#007f79" : "#42d6c2";
  if (hd) {
    g.fillStyle = "white";
    g.fillRect(0, 0, w, h);
  }
  g.fillStyle = ink;
  if (!isStudy()) {
    g.fillText("100 N    ·    U3 mm   /   640 E", 10, 20);
    for (let [i, k] of ["linear", "nl"].entries()) {
      const v = cases[k].levels[0].tip_mean_mm;
      g.fillStyle = accent;
      g.fillRect(90, 36 + i * 29, (-v * (w - 210)) / 190, 12);
      g.fillStyle = ink;
      g.fillText(k, 10, 47 + i * 29);
      g.fillText(fmt(v), w - 105, 47 + i * 29);
    }
    chartPoints = [];
    return;
  }
  const m = $("metric").selectedIndex,
    log = !$("axis").selectedIndex;
  const values = rows.map(
      (r) =>
        [
          r.change * 100,
          metric(r),
          100 * (plate ? r.finite_error : r.theory_error),
        ][m],
    ),
    limit = [tol() * 100, ref(), plate ? 1.5 : 1][m];
  const valid = values.filter(Number.isFinite),
    lo = Math.min(limit, ...valid, m === 1 ? limit : 0),
    hi = Math.max(limit, ...valid),
    span = hi - lo || 1;
  if (hd) {
    g.textAlign = "right";
    g.fillText(
      plate
        ? "CPS6 · " + params.traction + " MPa · Kt gross"
        : "C3D8I · " + params.load + " N · U3 mm",
      w - 15,
      13,
    );
    g.textAlign = "left";
  }
  const x0 = level(rows[0]),
    x1 = level(rows.at(-1)),
    y = (v) => 30 + ((hi - v) / span) * (h - 56),
    x = (v) =>
      68 +
      (w - 103) *
        (log ? Math.log(v / x0) / Math.log(x1 / x0) : (v - x0) / (x1 - x0));
  const pts = rows.map((r, i) => [x(level(r)), y(values[i])]);
  if (!hd) chartPoints = pts;
  g.fillText(
    [
      t("相邻变化 %|Change %"),
      plate ? "Kt · gross" : "U3 · mm",
      t("参考偏差 %|Reference error %"),
    ][m] +
      "    /    " +
      (plate ? t("孔弧分段|Arc divisions") : t("单元数|Elements")) +
      "    ·    " +
      (m === 1 ? t("参考|Ref.") : t("阈值|Limit")) +
      " " +
      fmt(limit),
    5,
    13,
  );
  if (
    !hd &&
    !plate &&
    w > 570 &&
    m === 0 &&
    rows[1].change <= tol() &&
    rows[2].change > tol()
  )
    g.fillText(
      t(
        "第 2 级单步达标，第 3 级再次超限|Step 2 passes alone, step 3 exceeds tolerance",
      ),
      w - 298,
      13,
    );
  for (let j = 0; j < 3; j++) {
    const v = lo + (span * j) / 2;
    g.fillText(Number(v.toPrecision(5)), 3, y(v) + 4);
    g.fillStyle = ink + "33";
    g.fillRect(63, y(v), w - 82, 1);
    g.fillStyle = ink;
  }
  g.strokeStyle = "#e39a4b";
  g.setLineDash([5, 4]);
  g.beginPath();
  g.moveTo(64, y(limit));
  g.lineTo(w - 18, y(limit));
  g.stroke();
  g.setLineDash([]);
  g.strokeStyle = accent;
  g.lineWidth = 2;
  g.beginPath();
  pts.forEach(([a, b]) => {
    if (Number.isFinite(b)) g.lineTo(a, b);
  });
  g.stroke();
  let last = -100;
  g.textAlign = "center";
  pts.forEach(([a, b], i) => {
    g.fillStyle = i === index ? accent : ink;
    if (a - last > 39 || i === index) {
      g.fillText(level(rows[i]), a, h - 5);
      last = a;
    }
    if (i === index) {
      g.fillStyle = accent + "55";
      g.fillRect(a - 1, 22, 2, h - 42);
    }
    if (!Number.isFinite(b)) return;
    g.fillStyle = accent;
    g.beginPath();
    g.arc(a, b, i === index ? 5 : 3, 0, 7);
    g.fill();
    if (i === index) {
      g.beginPath();
      g.arc(a, b, 8, 0, 7);
      g.stroke();
    }
  });
}
function nearest(e) {
  let d = Infinity,
    id;
  chartPoints.forEach(([x, y], i) => {
    const a = Math.hypot(
      x - e.offsetX,
      Number.isFinite(y) ? (y - e.offsetY) * 0.25 : 24,
    );
    if (a < d) {
      d = a;
      id = i;
    }
  });
  return id;
}
$("chart").onclick = (e) => {
  if (isStudy() && chartPoints.length) go(nearest(e));
};
$("chart").onmousemove = (e) => {
  if (!isStudy()) return;
  const r = rows[nearest(e)];
  if (!r) return;
  $("tip").textContent =
    level(r) +
    " · " +
    (plate ? "Kt " : "U3 ") +
    fmt(metric(r)) +
    " · Δ " +
    pct(r.change);
  $("tip").style.left =
    Math.max(0, Math.min(e.offsetX, $("chart").clientWidth - 225)) + "px";
  $("tip").hidden = false;
};
$("chart").onmouseleave = () => ($("tip").hidden = true);
$("case").onchange = (e) => switchCase(e.target.value);
$("level").oninput = (e) => go(+e.target.value);
$("lang").onclick = () => {
  en = !en;
  $("guide").href = en
    ? "https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.en.md"
    : "https://github.com/Amano-Tooko/cae-lanes/blob/main/docs/viewer/README.md";
  const limits = [low, high];
  labels();
  refresh();
  [low, high] = limits;
  $("lo").value = low;
  $("hi").value = high;
  draw();
  if (selected) selectNode(selected.n, selected.f);
};
$("theme").onclick = () => {
  document.body.classList.toggle("light");
  draw();
  chart();
};
$("screen").onclick = () =>
  document.fullscreenElement
    ? document.exitFullscreen()
    : document.documentElement.requestFullscreen();
$("solo").onclick = () => document.body.classList.toggle("focus");
document.onkeydown = (e) => {
  if (e.key === "Escape") document.body.classList.remove("focus");
};
$("field").onchange = (e) => {
  field = e.target.selectedIndex;
  colorize();
  refresh();
  draw();
};
$("full").onchange = (e) => {
  full = e.target.checked;
  selected = null;
  geometry(data);
  refresh();
  fit();
};
$("mode").onchange = (e) => {
  mode = e.target.selectedIndex;
  fit();
};
$("factor").onchange = (e) => {
  e.target.value = Math.max(0, Math.min(1e5, +e.target.value));
  $("slider").value = e.target.value;
  fit();
};
$("slider").oninput = (e) => {
  $("factor").value = e.target.value;
  draw();
};
for (let id of ["marks", "bc", "wire", "palette", "persp"])
  $(id).onchange = () => draw();
for (let id of ["axis", "metric"]) $(id).onchange = () => chart();
$("auto").onclick = () => {
  refresh();
  draw();
};
$("lo").onchange = $("hi").onchange = () => {
  if (+$("hi").value > +$("lo").value) {
    low = +$("lo").value;
    high = +$("hi").value;
    draw();
  } else {
    $("lo").value = low;
    $("hi").value = high;
  }
};
for (const [id, view] of Object.entries({
  xy: [0, Math.PI / 2],
  xz: [0, 0],
  yz: [Math.PI / 2, 0],
  iso: [Math.PI / 4, 0.615],
  fit: null,
}))
  $(id).onclick = () => fit(view);
$("rim").onclick = () => {
  center = [0, params.diameter / 2, 0];
  panX = panY = az = 0;
  el = Math.PI / 2;
  zoom = (canvas.clientHeight * params.length) / (params.diameter * 1.3);
  draw();
};
$("play").onclick = () => {
  if (running) {
    cancelAnimationFrame(frameId);
    running = false;
    $("play").textContent = "▶";
    return;
  }
  if (!mesh) return;
  if (!mode) mode = $("mode").selectedIndex = 1;
  running = true;
  $("play").textContent = "Ⅱ";
  const start = performance.now() - Math.acos(1 - 2 * phase) * 650;
  const began = performance.now();
  let complete = false;
  function frame(now) {
    if (!running) return;
    phase = (1 - Math.cos((now - start) / 650)) / 2;
    draw();
    if (!complete && now - began >= 1300 * Math.PI) {
      complete = true;
      community.qualify();
    }
    frameId = requestAnimationFrame(frame);
  }
  frameId = requestAnimationFrame(frame);
};
new ResizeObserver(() => {
  if (mesh) {
    fit();
    chart();
  }
}).observe($("stage"));
function save(blob, suffix) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = key() + "-" + fields[field].replaceAll("|", "") + suffix;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
$("export").onchange = (e) => {
  const i = e.target.selectedIndex;
  e.target.selectedIndex = 0;
  if (i === 5)
    return save(
      new Blob([
        [
          "id,x_mm,y_mm,z_mm,U1_mm,U2_mm,U3_mm" +
            (plate
              ? ",avgS11_MPa,avgS22_MPa,avgS33_MPa,avgS12_MPa,avgS13_MPa,avgS23_MPa"
              : ""),
          ...data.nodes.map((a) => a.join(",")),
        ].join("\n"),
      ]),
      ".csv",
    );
  if (i === 6)
    return save(
      new Blob([JSON.stringify({ report, index, ...data })]),
      ".json",
    );
  if (i === 7)
    return save(
      new Blob([
        '<!DOCTYPE html><meta charset="utf-8"><style>body{font:15px system-ui;max-width:820px;margin:auto}dd{color:teal}</style><h1>cae-lanes · CalculiX</h1>' +
          checkHTML(),
      ]),
      ".html",
    );
  const c = document.createElement("canvas");
  if (i === 4) chart(c, true);
  else {
    const prev = mode;
    if (i === 3) mode = 3;
    draw(Math.max(2, 2400 / canvas.clientWidth), i === 2);
    c.width = canvas.width;
    c.height = canvas.height;
    const g = c.getContext("2d");
    if (i !== 2) {
      g.fillStyle = getComputedStyle(document.body).getPropertyValue("--bg");
      g.fillRect(0, 0, c.width, c.height);
    }
    g.drawImage(canvas, 0, 0);
    g.drawImage($("hud"), 0, 0);
    mode = prev;
    draw();
  }
  c.toBlob((b) => save(b, ".png"));
};
$("scene").ondblclick = () => fit();
window.onerror = (msg) => {
  $("busy").textContent = msg;
};

let meshReady = false,
  tourToken = 0,
  touring = false;
$("beamEntry").onclick = () => switchCase("beam");
$("plateEntry").onclick = () => switchCase("plate");
function endTour() {
  if (running) {
    stop();
    draw();
  }
  tourToken++;
  touring = false;
  $("caption").hidden = true;
  $("tour").textContent = t($("tour").dataset.t);
}
for (const type of ["pointerdown", "keydown", "wheel", "change"]) {
  document.addEventListener(
    type,
    (e) => {
      if (touring && e.isTrusted && e.target !== $("tour")) endTour();
    },
    true,
  );
}
$("tour").onclick = async () => {
  if (touring) return endTour();
  touring = true;
  const id = ++tourToken,
    k = nameKey,
    isPlate = k === "plate";
  $("tour").textContent = t("Ⅱ 结束演示|Ⅱ End tour");
  const caption = (s) => {
    $("caption").textContent = t(s);
    $("caption").hidden = false;
  };
  const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  try {
    if (!(await switchCase(k, 0)) || id !== tourToken) return;
    $("tour").textContent = t("Ⅱ 结束演示|Ⅱ End tour");
    $("marks").checked = false;
    $("wire").checked = true;
    mode = $("mode").selectedIndex = 3;
    fit();
    caption(
      isPlate
        ? "01   ¼ 对称模型 · 毛截面 10 MPa|01   Quarter plate · Gross 10 MPa"
        : "01   10 个实体单元 · 端载荷 1 N|01   10 solid cells · 1 N tip load",
    );
    await pause(1900);
    if (id !== tourToken) return;
    if (isPlate) {
      $("rim").click();
      $("bc").checked = false;
      draw();
    }
    for (let j = 1; j < rows.length; j++) {
      if (!(await go(j)) || id !== tourToken) return;
      caption(
        "02   " +
          level(current) +
          (isPlate
            ? " 段 · 孔边加密|02   " + level(current) + " bore divisions"
            : " 单元 · 网格细化|02   " + level(current) + " solid cells"),
      );
      await pause(700);
      if (id !== tourToken) return;
    }
    mode = $("mode").selectedIndex = isPlate ? 0 : 2;
    $("wire").checked = false;
    if (isPlate) {
      full = $("full").checked = true;
      geometry(data);
      refresh();
      $("rim").click();
    } else fit();
    caption(
      isPlate
        ? "03   S11 · 外推节点平均 · MPa|03   S11 · Extrapolated nodal mean · MPa"
        : "03   位移幅值 · 静力缩放 · mm|03   Displacement · Static scaling · mm",
    );
    if (!isPlate) $("play").click();
    await pause(2300);
    if (id !== tourToken) return;
    stop();
    draw();
    if (isPlate) {
      const f = mesh.faces.find((f) =>
        f.ids.some((i) => mesh.points[i][0] === data.crown),
      );
      selectNode(
        data.nodes.find((n) => n[0] === data.crown),
        f,
      );
      caption(
        t("04   孔顶 S11  |04   Crown S11  ") +
          fmt(current.crown_s11_MPa) +
          " MPa",
      );
    } else {
      $("metric").selectedIndex = 0;
      chart();
      caption(
        t("04   相邻变化  |04   Change  ") +
          pct(rows[1].change) +
          " → " +
          pct(rows[2].change) +
          " > " +
          pct(tol()),
      );
    }
    await pause(2600);
    if (id !== tourToken) return;
    $("metric").selectedIndex = 1;
    chart();
    caption(
      isPlate
        ? t("05   毛截面 Kt |05   Gross Kt ") +
            fmt(metric(current)) +
            t(" · 有限宽 | · Finite ") +
            fmt(ref())
        : t("05   端面均值 |05   Tip mean ") +
            fmt(metric(current)) +
            " mm · RF3 " +
            fmt(current.root_rf3_N) +
            " N · " +
            (report.passed ? "PASS" : "FAIL"),
    );
    await pause(3600);
  } finally {
    if (tourToken === id) endTour();
  }
};
const query = new URLSearchParams(location.search);
// Public Pages only. File previews and the Python viewer never contact the API.
const community = (() => {
  const repo = $("star").href;
  const cacheKey = "cae-lanes:stars:v1";
  const promptKey = "cae-lanes:support:v1";
  const ttl = 6 * 60 * 60 * 1000;
  const pages = location.protocol === "https:" && location.hostname === "amano-tooko.github.io" &&
    location.pathname.startsWith("/cae-lanes/");
  function read(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ }
  }
  function valid(n) {
    return Number.isSafeInteger(n) && n >= 0;
  }
  function display(count) {
    if (!valid(count)) return;
    $("starCount").textContent = String(count);
    $("starCount").hidden = false;
  }
  async function stars() {
    const now = Date.now();
    const cached = read(cacheKey);
    if (valid(cached?.at) && cached.at <= now && now - cached.at < ttl &&
        (valid(cached.count) || cached.count === null)) {
      display(cached.count);
      return;
    }
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);
    try {
      const res = await fetch("https://api.github.com/repos/Amano-Tooko/cae-lanes", {
        credentials: "omit", referrerPolicy: "no-referrer", redirect: "error",
        signal: controller.signal,
      });
      if (!res.ok) throw Error(res.status);
      const count = (await res.json()).stargazers_count;
      if (!valid(count)) throw Error("Invalid count");
      save(cacheKey, { at: now, count });
      display(count);
    } catch {
      // Back off on outages and rate limits. Never substitute a made-up number.
      save(cacheKey, { at: now, count: null });
    } finally {
      clearTimeout(timeout);
    }
  }

  $("repository").href = $("supportLink").href = repo;
  $("record").checked = query.get("record") === "1";
  const menu = $("feedback");
  document.addEventListener("pointerdown", (e) => {
    if (menu.open && !menu.contains(e.target)) menu.open = false;
  });
  menu.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
  menu.addEventListener("click", (e) => {
    if (e.target.closest("a")) menu.open = false;
  });
  function translate() {
    $("manual").href = $("guide").href;
    $("star").title = t("在 GitHub 上支持 cae-lanes ↗|Star cae-lanes on GitHub ↗");
    $("dismiss").title = t("永久关闭|Never show again");
    $("dismiss").setAttribute("aria-label", $("dismiss").title);
    for (const [id, template] of [["bug","bug_report"], ["feature","feature_request"]]) {
      const url = new URL(repo + "/issues/new");
      url.searchParams.set("template", template + ".md");
      // Only public case labels are eligible. Never serialize local job metadata.
      const label = Object.hasOwn(names, nameKey) ? t(names[nameKey]) : t("本地查看器|Local viewer");
      url.searchParams.set("title", "[" + id + "] " + label + " · ");
      $(id).href = url.href;
    }
  }

  let seen = !!read(promptKey);
  let timer, scheduled = false, next = 0, study;
  const visited = new Set();
  let visitTimer;
  function dismiss() {
    seen = true;
    clearTimeout(timer);
    $("support").hidden = true;
    save(promptKey, "dismissed");
  }
  $("dismiss").onclick = $("star").onclick = $("supportLink").onclick = dismiss;
  $("record").onchange = () => {
    if ($("record").checked) $("support").hidden = true;
    menu.open = false;
  };
  function qualify() {
    if (seen || $("record").checked) return;
    clearTimeout(timer);
    function show() {
      if (seen || $("record").checked || read(promptKey)) return;
      if (touring || !meshReady || document.hidden || document.fullscreenElement ||
          document.body.classList.contains("focus") || $("modal").open) {
        timer = setTimeout(show, 1500);
        return;
      }
      seen = true;
      save(promptKey, "seen");
      $("support").hidden = false;
    }
    timer = setTimeout(show, 1800);
  }
  function loaded(i) {
    if (pages && !scheduled) {
      scheduled = true;
      if (window.requestIdleCallback) window.requestIdleCallback(stars, { timeout: 3500 });
      else setTimeout(stars, 800);
    }
    clearTimeout(visitTimer);
    if (nameKey.startsWith("job")) return qualify();
    if (!["beam", "plate", "linear", "nl"].includes(nameKey)) return;
    visitTimer = setTimeout(() => {
      if (!meshReady || document.hidden) return;
      visited.add(nameKey === "plate" ? "plate" : "beam");
      if (visited.size === 2) qualify();
    }, 1000);
    if (study !== nameKey) { next = 0; study = nameKey; }
    next = i === 0 ? 1 : i === next ? next + 1 : 0;
    if (rows.length > 1 && next === rows.length) qualify();
  }
  return { translate, loaded, qualify };
})();

en = query.get("lang")==="en";
const entry = new Map([["beam","beam"],["plate","plate"],["nonlinear","nl"],["linear","linear"]]);
switchCase(entry.get(query.get("case")) || "beam");

// Public capability guide. All labels and commands are fixed, never fetched.
function responseGuide() {
  const structural = "--column ../column-run --dynamics ../dyn-run";
  const rows = [
    ["SOL 105", "线性屈曲|Buckling", structural,
      "切换屈曲振型与网格，对照 Euler 临界力。线性特征值不能预测真实崩塌。|Switch modes and meshes. Compare the linear critical load with Euler’s estimate. Physical collapse requires a separate analysis."],
    ["SOL 103", "固有振型|Normal modes", structural,
      "比较双自由度系统的固有频率与振型。归一化振幅仅用于演示。|Compare two natural frequencies and mode shapes. Animation uses normalized amplitudes."],
    ["SOL 108 / 111", "谐波响应|Harmonic", structural,
      "在复位移曲线上选频，对照直接法与模态法的幅值、相位和共振峰。|Pick a frequency and compare amplitude, phase and resonance peaks from direct and modal solutions."],
    ["SOL 109 / 112", "瞬态响应|Transient", structural,
      "拖动冲击响应时程，对照直接法和模态法，检查衰减率。|Scrub the impulse response and check the decay rate against direct and modal solutions."],
    ["Explicit · U₁", "显式振动|Axial vibration", "--explicit ../explicit-run",
      "查看固定端杆的轴向振动，比较位移、速度和能量。|Replay axial motion of a fixed-free rod and inspect displacement, velocity and energy."],
    ["Explicit · F", "接触碰撞|Rod impact", "--impact ../impact-run",
      "定位两杆的接触与分离，检查接触力、冲量与动量。|Locate first contact and separation. Compare force impulse with momentum transfer."],
    ["2D · p", "直管声场|Straight duct", "--duct ../duct-run",
      "沿直管查询复声压，以平面波解复核幅相。|Probe complex pressure along the duct and check it against the plane-wave solution."],
    ["2D · TL", "支管消声器|Side branch", "--muffler ../muffler-run",
      "在透射损失曲线上选频，检查声压与功率平衡。|Select a transmission-loss sample to inspect the pressure field and power balance."],
    ["3D · TL", "声学黑洞|Sonic black hole", "--sbh ../sbh-run",
      "剖切三维四面体声场，对照无环支管。离散峰位与峰高尚未严格收敛。|Slice the tetrahedral field and compare with an unbaffled branch. Peak frequencies and heights have not strictly converged."],
  ];
  modal(
    '<div id="capabilities"><h2>' + t("本机响应分析|Local response studies") + '</h2><p>' +
    t("此处仅提供操作指南。在线可回放梁与开孔板。下列工况需在本机持证求解，使用自己的结果。|Guide only. The live demo replays the beam and plate. Use licensed solvers locally to generate your own results for these studies.") +
    '</p><div id="studyOptions">' + rows.map(([id, title], i) =>
      '<button type="button" aria-controls="studyInfo" data-index="' + i + '"><small>' + id + '</small>' + t(title) + '</button>'
    ).join("") + '</div><div id="studyInfo" aria-live="polite"></div>' +
    '<a target="_blank" rel="noopener noreferrer" href="https://github.com/Amano-Tooko/cae-lanes/blob/v0.7.0/docs/viewer/' +
    (en ? 'responses.en.md' : 'responses.md') + '">' + t("安装与复现步骤 ↗|Setup and reproduction guide ↗") + '</a></div>'
  );
  const choices = Array.from($("studyOptions").children);
  function select(i) {
    choices.forEach((e, j) => e.setAttribute("aria-pressed", String(i === j)));
    $("studyInfo").innerHTML = '<p>' + t(rows[i][3]) + '</p><small>' +
      t("已有本机结果时运行|Run with existing local results") +
      '</small><pre>cae-lanes-response ' + rows[i][2] + '</pre>';
  }
  choices.forEach((e, i) => e.onclick = () => select(i));
  select(8);
}
$("responseGuide").onclick = (event) => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  responseGuide();
};
if (query.get("guide") === "responses") responseGuide();
