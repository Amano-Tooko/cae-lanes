"use strict";
// This file runs only in the loopback viewer. render.js provides the shared
// WebGL program, camera, projection, pointer picking and buffer disposal.
const query = new URLSearchParams(location.search);
let en = query.get("lang") === "en";
const t = (s) => s.split("|")[+en] ?? s;
const num = (v, n = 6) => Number(v.toPrecision(n)).toString();
const pct = (v) => num(v * 100, 4) + "%";
const pairList = (a) =>
  "<dl>" +
  a.map(([k, v]) => "<dt>" + t(k) + "</dt><dd>" + v + "</dd>").join("") +
  "</dl>";
const options = (a) =>
  a.map(([k, v]) => '<option value="' + k + '">' + t(v) + "</option>").join("");
const TAU = 2 * Math.PI;
const names = {
  buckling: [
    "屈曲模态|Buckling",
    "SOL 105",
    "M2 19h20M2 18Q12 -8 22 18M2 15v6M22 15v6",
  ],
  modal: ["固有振型|Normal modes", "SOL 103", "M1 12Q6 -6 12 12T23 12M1 12h22"],
  sweep: [
    "谐波响应|Harmonic",
    "SOL 108 / 111",
    "M2 19h20M2 15L6 13 9 3 12 16 16 12 18 8 21 15",
  ],
  pulse: [
    "冲击衰减|Transient",
    "SOL 109 / 112",
    "M1 12L4 2 7 21 10 5 13 17 16 9 19 14 22 12",
  ],
  bar: [
    "显式动力学|Explicit",
    "Abaqus / Explicit",
    "M2 7h20v10H2zM7 7v10M12 7v10M17 7v10",
  ],
  impact: [
    "接触碰撞|Rod impact",
    "Abaqus / Explicit",
    "M1 8h8v8H1zM15 8h8v8h-8zM12 2v5m0 10v5M9 3l1 3m4 0 1-3",
  ],
  duct: [
    "管道声场|Duct acoustics",
    "COMSOL · 2D",
    "M2 8v8M6 6v12M10 3v18M14 7v10M18 5v14M22 9v6",
  ],
  muffler: [
    "支管消声器|Side branch",
    "COMSOL · 2D",
    "M2 5h20v6h-7v10H9V11H2zM5 8h4m6 0h4",
  ],
  sbh: [
    "声学黑洞|Sonic black hole",
    "COMSOL · 3D",
    "M1 3h22v5h-6v13H7V8H1zM7 11h2m6 0h2M7 14h3m4 0h3M7 17h4m2 0h4",
  ],
};
let book,
  kind,
  job,
  choice,
  level,
  index,
  probe,
  phase = 1,
  angle,
  running = false;
let params, active, axis, traces, nodePositions, deformation, extrema, anchor;
let autoScale = true;
let playingFrame,
  lastTick,
  clock,
  chartArea,
  dragging,
  graph,
  sampleValue,
  unit;
const isMode = () => ["buckling", "modal"].includes(kind);
const isTime = () => ["pulse", "bar", "impact"].includes(kind);
const acoustic = () => ["duct", "muffler", "sbh"].includes(kind);
const rods = () => ["bar", "impact"].includes(kind);
const isMass = () => ["modal", "sweep", "pulse"].includes(kind);
const dyn = () => book.series[job];
const metric = () => book.metrics.responses[job];
const amp = (a) => Math.max(...a.map(Math.abs));
const degrees = (re, im) => (Math.atan2(im, re) * 360) / TAU;
const signal = (re, im) => re * Math.cos(angle) - im * Math.sin(angle);
const selectedPoint = () => Math.max(0, probe - 1);
const modeButton = (i, label, on) =>
  '<button data-choice="' +
  i +
  '" class="' +
  (on ? "active" : "") +
  '">' +
  label +
  "</button>";
const keyLabels = () =>
  Object.keys(names).filter((k) =>
    ["bar", "duct", "impact", "muffler", "sbh"].includes(k)
      ? book[k]
      : book.column,
  );
const narrow = () => canvas.clientWidth < 550;
const put = (id, text) => {
  $(id).textContent = text;
};
function nearest(xs, value) {
  let l = 0,
    r = xs.length - 1;
  while (l < r) {
    const i = (l + r) >> 1;
    if (xs[i] < value) l = i + 1;
    else r = i;
  }
  return l && Math.abs(xs[l - 1] - value) < Math.abs(xs[l] - value) ? l - 1 : l;
}

let part, sectionMode, cutDepth, closeup;
const volumeLabel = (i) => (i < active.xyz.length ? "V" : "S") + (i + 1);
function setSection(keep = true) {
  const target = keep
    ? nodePositions[probe]
    : [active.length / 2, -active.depth, 0];
  part = cutVolume(active, sectionMode, cutDepth);
  nodePositions = part.xyz;
  let best = Infinity;
  for (const i of part.visible) {
    const v = nodePositions[i];
    const d =
      (v[0] - target[0]) ** 2 +
      (v[1] - target[1]) ** 2 +
      (v[2] - target[2]) ** 2;
    if (d < best) {
      probe = i;
      best = d;
    }
  }
}
function volumeOptions() {
  // For large meshes keep the list short. All visible vertices can be picked.
  const sel = $("field"),
    stride = Math.ceil(part.visible.length / 100);
  const ids = part.visible.filter((v, i) => v === probe || i % stride === 0);
  sel.innerHTML = options(ids.map((v) => [v, volumeLabel(v)]));
  sel.value = probe;
}
function changeSection() {
  setSection();
  $("cutDepth").value = cutDepth;
  $("cutDepth").disabled = sectionMode === "full";
  put("depthLabel", "Z · " + cutDepth + " mm");
  volumeOptions();
  construct();
  update();
}
function shell() {
  $("busy").textContent = t("正在读取复核结果…|Reading verified results…");
  $("right").innerHTML =
    '<h3 id="readTitle"></h3><section id="reading" class="kv"></section>' +
    '<h3 id="displayTitle"></h3><section><label><span id="fieldTitle"></span><select id="field"></select></label>' +
    '<div id="scaleBlock"><label><span id="factorTitle"></span><input type="number" id="factor" min="0" step="any"></label>' +
    '<input id="slider" type="range" min="0"></div><label><span id="palTitle"></span>' +
    '<select id="palette"><option>Spectrum</option><option>Viridis</option><option>Cool / Warm</option></select></label>' +
    '<div class="checks">' +
    [
      ["wire", "网格|Mesh"],
      ["persp", "透视|Perspective"],
      ["ghost", "原始轮廓|Reference"],
      ["marks", "标注|Labels"],
      ["adapt", "自动倍率|Auto scale"],
    ]
      .map(
        ([id, label]) =>
          '<label><input type="checkbox" id="' +
          id +
          '"><span data-t="' +
          label +
          '"></span></label>',
      )
      .join("") +
    '</div></section><h3 id="verifyTitle"></h3><section id="proof"></section>';
  $("marks").checked = true;
  $("field").parentElement.insertAdjacentHTML(
    "beforebegin",
    '<div id="sectionPanel" hidden><label><span data-t="剖视|Section"></span><select id="sectionMode"></select></label>' +
      '<label><span id="depthLabel"></span><input id="cutDepth" type="range" min="-36" max="36" step="1"></label></div>',
  );
  $("sectionMode").onchange = (e) => {
    sectionMode = e.target.value;
    changeSection();
  };
  let cutFrame;
  $("cutDepth").oninput = (e) => {
    const value = +e.target.value;
    cancelAnimationFrame(cutFrame);
    cutFrame = requestAnimationFrame(() => {
      if (kind === "sbh" && sectionMode !== "full") {
        cutDepth = value;
        changeSection();
      }
    });
  };
  $("rim").hidden = true;

  $("level").parentElement.querySelector("b").id = "seekTitle";
  $("level").parentElement.querySelector("i").remove();
  document.querySelector("main aside h3").removeAttribute("data-t");
  document.querySelector("main aside h3").id = "listTitle";
  $("case").onchange = (e) => {
    if (e.target.value === "static")
      location.assign("/?lang=" + (en ? "en" : "zh"));
    else openStudy(e.target.value);
  };
  $("lang").onclick = () => {
    en = !en;
    const url = new URL(location.href);
    url.searchParams.set("lang", en ? "en" : "zh");
    history.replaceState(null, "", url);
    labels();
    update();
  };
  $("theme").onclick = () => {
    document.body.classList.toggle("light");
    chart();
    draw();
  };
  $("screen").onclick = () =>
    document.fullscreenElement
      ? document.exitFullscreen()
      : document.documentElement.requestFullscreen();
  $("solo").onclick = () => {
    document.body.classList.toggle("focus");
    if (document.body.classList.contains("focus")) {
      $("solo").textContent = t("退出|Exit");
    } else $("solo").textContent = t($("solo").dataset.t);
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("focus"))
      $("solo").click();
    if (["INPUT", "SELECT", "BUTTON"].includes(e.target.tagName)) return;
    if (e.code === "Space") {
      e.preventDefault();
      $("play").click();
    }
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      seek(+$("level").value + (e.key === "ArrowLeft" ? -1 : 1));
    }
  });
  for (const [id, view] of Object.entries({
    iso: [0.48, 0.45],
    xy: [0, Math.PI / 2],
    xz: [0, 0],
    yz: [Math.PI / 2, 0],
    fit: null,
  }))
    $(id).onclick = () => fitResponse(view);
  $("field").onchange = (e) => {
    probe = +e.target.value;
    if (isMode()) index = probe;
    update();
  };
  $("slider").oninput = () => {
    autoScale = false;
    $("adapt").checked = false;
    $("factor").value = $("slider").value;
    draw();
  };
  $("adapt").onchange = () => {
    autoScale = $("adapt").checked;
    update(false);
  };
  $("factor").onchange = () => {
    autoScale = false;
    $("adapt").checked = false;
    $("slider").value = $("factor").value;
    $("factor").value = $("slider").value;
    draw();
  };
  $("ghost").onchange = () => {
    mode = $("ghost").checked ? 2 : 1;
    draw();
  };
  for (const id of ["wire", "marks", "persp", "palette"])
    $(id).onchange = () => draw();
  $("metric").onchange = () => {
    buildChart();
    showReading();
    chart();
  };
  $("level").oninput = () => seek(+$("level").value);
  $("axis").onchange = () => {
    lastTick = performance.now();
  };
  $("play").onclick = toggle;
  $("chart").onpointerdown = (e) => {
    $("chart").setPointerCapture(e.pointerId);
    dragging = true;
    scrub(e.offsetX);
  };
  $("chart").onpointermove = (e) => {
    if (dragging) scrub(e.offsetX);
  };
  $("chart").onpointercancel = $("chart").onpointerup = () =>
    (dragging = false);
  $("export").onchange = download;
  $("studies").onclick = (e) => {
    const btn = e.target.closest("[data-choice]");
    if (!btn) return;
    if (kind === "impact" || kind === "muffler" || kind === "sbh") {
      choice = +btn.dataset.choice;
      if (acoustic() && choice) pause();
      labels();
      update();
    } else openStudy(kind, +btn.dataset.choice, level);
  };
  $("tree").onclick = (e) => {
    const btn = e.target.closest("[data-case]");
    if (btn) openStudy(btn.dataset.case);
  };
  $("proof").onclick = (e) => {
    const btn = e.target.closest("[data-index]");
    if (btn) seek(+btn.dataset.index);
  };
}

function labels() {
  document.documentElement.lang = en ? "en" : "zh";
  document.querySelectorAll("[data-t]").forEach((el) => {
    el.textContent = t(el.dataset.t);
  });
  put("lang", en ? "中" : "EN");
  $("export").innerHTML = options([
    ["", "导出 ↗|Export ↗"],
    ["model", "模型 PNG|Model PNG"],
    ["plot", "曲线 PNG|Plot PNG"],
    ["csv", "CSV"],
  ]);
  document.title = "cae-lanes · " + t(names[kind][0]);
  $("case").innerHTML = options([
    ...keyLabels().map((k) => [k, names[k][0]]),
    ["static", "← 静力与网格收敛|← Static studies"],
  ]);
  $("case").value = kind;
  put(
    "solver",
    (rods() || acoustic() ? "" : "MSC Nastran · ") +
      (job ? "SOL " + job.slice(1) : names[kind][1]),
  );
  document.querySelector("header small").textContent =
    kind === "buckling" ? "mm · N" : acoustic() ? "m · Pa · Hz" : "m · kg · s";
  put(
    "status",
    t(
      kind === "muffler" || kind === "sbh"
        ? "● 本地结果 · 功率复核|● Local · Power checked"
        : "● 本地结果 · 复核通过|● Local · Verified",
    ),
  );
  put("listTitle", t("响应分析|Response studies"));
  put("displayTitle", t("显示设置|Display"));
  put("fieldTitle", t(acoustic() ? "采样点|Sample" : "查询节点|Probe"));
  put("palTitle", t("色谱|Palette"));
  put(
    "factorTitle",
    t(isMode() ? "示意振幅|Display amplitude" : "变形倍率|Magnification") +
      (isMode() ? (kind === "buckling" ? " · mm" : " · m") : ""),
  );
  put("verifyTitle", t("数值复核|Verification"));
  put("readTitle", t("当前响应|Current response"));
  $("tree").innerHTML = keyLabels()
    .map((k) => {
      const [title, desc, icon] = names[k];
      return (
        '<button data-case="' +
        k +
        '" class="' +
        (kind === k ? "active" : "") +
        '"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round"><path d="' +
        icon +
        '"/></svg><span>' +
        t(title) +
        "</span><small>" +
        desc +
        "</small></button>"
      );
    })
    .join("");
  let switches = [],
    info,
    desc,
    note;
  if (kind === "buckling") {
    switches = active.modes.map(
      (m, i) => t("模态 |Mode ") + (i + 1) + " · λ " + num(m.factor, 7),
    );
    info = t("铰支柱 · 线性特征值屈曲|Pin-ended column · linear buckling");
    desc = [
      ["单元|Elements", level + " CBAR"],
      ["柱长|Length", "1,000 mm"],
      ["截面|Section", "10 × 15 mm"],
      ["参考压力|Reference", "1,000 N"],
    ];
    note = t(
      "振型按最大平移归一化。正弦往复仅示意形状，不代表崩塌或瞬态过程。|Normalized shape. Oscillation illustrates the mode only, not collapse or a transient.",
    );
  } else if (isMass()) {
    const modal = kind === "modal",
      sweep = kind === "sweep";
    switches = modal
      ? book.metrics.modes.map(
          (m, i) => t("振型 |Mode ") + (i + 1) + " · " + num(m.hz) + " Hz",
        )
      : (sweep ? ["108", "111"] : ["109", "112"]).map(
          (v, i) =>
            "SOL " + v + " · " + t(i ? "模态法|Modal" : "直接法|Direct"),
        );
    info = t(
      modal
        ? "无阻尼特征向量|Undamped eigenvectors"
        : sweep
          ? "4–32 Hz · 复频响|4–32 Hz · complex response"
          : "20 ms 三角冲击|20 ms triangular pulse",
    );
    desc = [
      ["质量|Mass", "2 × 1 kg"],
      ["刚度 k|Stiffness k", "10 kN/m"],
      ["阻尼 c|Damping c", modal ? "—" : "5 N·s/m"],
      ["载荷|Load", modal ? "—" : sweep ? "10 N" : "10 N · 20 ms"],
    ];
    note = t(
      "方块、弹簧与阻尼器为集中参数符号。颜色和位移取自节点 T1。|Blocks, springs and dampers are symbols. Color and motion use nodal T1.",
    );
  } else if (kind === "impact") {
    switches = [t("轴向速度|Axial velocity"), t("轴向位移|Displacement")];
    info = t(
      "硬接触 · 无摩擦 · 真实比例|Hard contact · frictionless · true scale",
    );
    desc = [
      ["单元|Elements", active.cells.length + " C3D8R"],
      ["单杆|Each rod", "400 × 80 × 80 mm"],
      ["间隙|Initial gap", "20 mm"],
      ["初速|Speed", "±5 m/s"],
    ];
    note = t(
      "两杆轴向正碰，横向受限。回放 ODB 实际帧，接触力取右杆端面合力。|Axial impact with lateral restraint. ODB frames and the resultant on the right face.",
    );
  } else if (kind === "sbh") {
    switches = [t("瞬时声压|Instantaneous"), t("声压幅值|Magnitude")];
    info = t(
      "三维压力声学 · 支管等效阻抗 · 1 Pa 入射波|3D acoustics · impedance walls · 1 Pa incident wave",
    );
    desc = [
      ["三维单元|Tetrahedra", active.tet.length + " TET"],
      ["环板|Baffles", active.bores.length + t(" 片 · 二次渐变| · quadratic")],
      ["孔半径|Bore radii", "26 → 6 mm"],
      ["支管|Branch", "Ø64 × 194 mm"],
    ];
    note = t(
      "灰色为环板截面。V 为顶点，S 为剖面插值。阻抗等效壁面耗散。|Gray = ring cuts. V = vertex, S = interpolation. Effective wall impedance.",
    );
  } else if (kind === "muffler") {
    switches = [t("瞬时声压|Instantaneous"), t("声压幅值|Magnitude")];
    info = t(
      "硬壁 · 无损 · 入射波归一至 1 Pa|Rigid walls · lossless · incident wave normalized to 1 Pa",
    );
    desc = [
      ["主管|Duct", "1,000 × 50 mm"],
      ["支管|Branch", "40 × 200 mm"],
      ["声速|Sound speed", "343 m/s"],
      ["频点|Frequencies", axis.length + " · 150–750 Hz"],
    ];
    note = t(
      "二维复声压，沿厚度拉伸示意。显示网格由采样点重建。TL 取入射与透射行波之比。|2D complex pressure. Extrusion for display. Triangles reconnect samples. TL uses separated waves.",
    );
  } else if (kind === "bar") {
    info = t("固定–自由杆 · 初速度激励|Fixed-free bar · initial velocity");
    desc = [
      ["长度|Length", "1 m"],
      ["截面|Section", "60 × 60 mm"],
      ["单元|Elements", "32 C3D8R"],
      ["端部初速|Tip speed", "1 m/s"],
    ];
    note = t(
      "真实 ODB 帧。只显示轴向位移。能量历史按帧时间插值。|Axial displacement from ODB frames. Energy interpolated to frame times.",
    );
  } else {
    info = t("压力声学 · 平面波传播|Pressure acoustics · plane wave");
    desc = [
      ["直管|Duct", "0.9 × 0.12 m"],
      ["声速|Speed", "343 m/s"],
      ["损耗因子|Loss η", "0.02"],
      ["入口|Inlet", "1 Pa"],
    ];
    note = t(
      "二维复声压场。显示三角形由导出采样点重建，不是求解器原始网格。|2D complex pressure. Display triangles reconnect exported points, not native elements.",
    );
  }
  $("note").innerHTML =
    "<b>" +
    t("模型参数|Model parameters") +
    "</b>" +
    pairList(desc) +
    "<p>" +
    note +
    "</p>";
  $("studies").innerHTML =
    '<a href="/?lang=' +
    (en ? "en" : "zh") +
    '">' +
    t("← 静力算例|← Static studies") +
    '</a><span class="sep"></span>' +
    switches.map((s, i) => modeButton(i, s, i === choice)).join("") +
    (kind === "sbh"
      ? '<button id="detail">' +
        t(closeup ? "查看全管|Whole duct" : "环板特写|Baffles") +
        "</button>"
      : "") +
    (kind === "buckling"
      ? '<select id="refine">' +
        options(
          book.column.levels.map((r) => [
            r.elements,
            r.elements + t(" 单元| elements"),
          ]),
        ) +
        "</select>"
      : "") +
    '<i></i><span class="info">' +
    info +
    "</span>";
  if (kind === "buckling") {
    $("refine").value = level;
    $("refine").onchange = () => openStudy(kind, choice, +$("refine").value);
  }
  $("sectionPanel").hidden = kind !== "sbh";
  if (kind === "sbh") {
    $("detail").onclick = () => {
      closeup = !closeup;
      if (closeup) {
        sectionMode = "open";
        cutDepth = 0;
      } else sectionMode = "cut";
      changeSection();
      labels();
      fitResponse(closeup ? [0.42, 0.82] : [0.17, 1.08]);
    };
    $("sectionMode").innerHTML = options([
      ["cut", "剖切实体|Cutaway"],
      ["open", "环腔内壁|Open shell"],
      ["plane", "声场切片|Slice"],
      ["full", "完整外表面|Full shell"],
    ]);
    $("sectionMode").value = sectionMode;
    $("cutDepth").value = cutDepth;
    $("cutDepth").disabled = sectionMode === "full";
    put("depthLabel", "Z · " + cutDepth + " mm");
    volumeOptions();
  } else
    $("field").innerHTML = options(
      nodePositions
        .map((p, i) => [i, (acoustic() ? "P" : "N") + (i + 1)])
        .slice(isMass() ? 1 : 0),
    );
  $("field").value = probe;
  $("scaleBlock").hidden = acoustic() || kind === "impact";
  $("ghost").parentElement.hidden = acoustic();
  put(
    "seekTitle",
    t(isMode() ? "节点|Node" : isTime() ? "时间|Time" : "频率|Frequency"),
  );
  const value = $("metric").value;
  $("metric").innerHTML = options(
    isMode()
      ? [["shape", "振型|Mode shape"]]
      : kind === "impact"
        ? [
            ["force", "接触力|Contact force"],
            ["gap", "端面间隙|Face gap"],
            ["speed", "质心速度|Mean velocity"],
            ["energy", "能量|Energy"],
            ["u", "节点位移|Node U1"],
          ]
        : kind === "sbh"
          ? [
              ["tl", "透射损失|TL"],
              ["plain", "无环对照|Plain vs SBH"],
              ["power", "功率分配|Power"],
              ["compare", "网格对照|Refinement"],
              ["both", "测点幅相|Amp + phase"],
              ["a", "声压幅值|Amplitude"],
              ["p", "相位|Phase"],
            ]
          : kind === "muffler"
            ? [
                ["tl", "透射损失|TL"],
                ["compare", "网格对照|Refinement"],
                ["power", "功率系数|Power"],
                ["both", "声压幅相|Amp + phase"],
                ["a", "声压幅值|Amplitude"],
                ["p", "相位|Phase"],
              ]
            : kind === "bar"
              ? [
                  ["u", "节点位移|Node U1"],
                  ["energy", "能量|Energy"],
                ]
              : kind === "pulse"
                ? [["u", "双节点位移|Displacements"]]
                : [
                    ["both", "幅值 + 相位|Amp + phase"],
                    ["a", "幅值|Amplitude"],
                    ["p", "相位|Phase"],
                  ],
  );
  if ([...$("metric").options].some((o) => o.value === value))
    $("metric").value = value;
  const speed = $("axis").value;
  $("axis").innerHTML = options([
    [".5", "0.5×"],
    ["1", "1×"],
    ["2", "2×"],
  ]);
  $("axis").value = [".5", "1", "2"].includes(speed) ? speed : "1";
  $("axis").title = t("回放速度|Replay speed");
  $("bar").innerHTML =
    "<b>" +
    t("仅本机|Local only") +
    "</b> · " +
    t(
      "拖动旋转 · 滚轮缩放 · 点击模型查询 · 拖动曲线选点 · 空格播放|Orbit · Wheel zoom · Pick model · Scrub plot · Space to play",
    ) +
    "  /  " +
    t(
      isTime()
        ? "1× 对应 10 s 回放|1× replays in 10 s"
        : "1× 对应 3 s 示意周期|1× uses a 3 s display cycle",
    );
  showProof();
}

let requestId = 0,
  volumeRequest;
async function openStudy(k, variant = 0, n = 64) {
  const ticket = ++requestId;
  if (k === "sbh" && book.sbh.lazy) {
    pause();
    put("busy", t("正在读取三维体网格…|Loading tetrahedra…"));
    try {
      volumeRequest ??= fetch("response-volume", {
        method: "POST",
        headers: { "X-CAE": "viewer", "Content-Type": "application/json" },
        body: "{}",
      }).then((r) => {
        if (!r.ok) throw Error("Volume unavailable");
        return r.json();
      });
      const data = await volumeRequest;
      if (ticket !== requestId) return;
      unpackPressure(data);
      book.sbh = data;
    } catch {
      volumeRequest = null;
      if (ticket === requestId) {
        put(
          "busy",
          t("三维数据读取失败，请重新选择|Volume unavailable. Select again."),
        );
        if (kind) $("case").value = kind;
      }
      return;
    }
  }
  const same = k === kind && (k === "sweep" || k === "pulse");
  const previous = {
    index,
    probe,
    angle,
    zoom,
    panX,
    panY,
    az,
    el,
    factor: $("factor").value,
  };
  pause();
  kind = k;
  part = null;
  choice = k === "sbh" ? 1 : variant;
  level = n;
  const url = new URL(location.href);
  url.searchParams.set("case", k);
  history.replaceState(null, "", url);
  job = null;
  active = null;
  angle = 0;
  let factor, maxScale, view;
  if (k === "buckling") {
    active = book.column.levels.find((r) => r.elements === n);
    nodePositions = active.modes[choice].shape.map((v, i) => [
      (1000 * i) / n,
      0,
      0,
    ]);
    index = probe = n / 2;
    factor = 145;
    maxScale = 280;
    view = choice ? [0.32, 0.33] : [0.25, 1.12];
  } else if (isMass()) {
    nodePositions = [
      [0, 0, 0],
      [1, 0, 0],
      [2, 0, 0],
    ];
    probe = 2;
    view = [0.34, 0.44];
    if (k === "modal") {
      index = 2;
      factor = 0.15;
      maxScale = 0.24;
    } else {
      job = (k === "sweep" ? ["f108", "f111"] : ["t109", "t112"])[choice];
      if (k === "sweep") {
        index = nearest(dyn().x, metric().peaks[0].hz);
        factor = 2.6;
        maxScale = 800;
        angle = -Math.atan2(dyn().imag[index][1], dyn().real[index][1]);
      } else {
        index = nearest(dyn().x, metric().peak_time_s);
        factor = 140;
        maxScale = 240;
      }
    }
  } else if (k === "impact") {
    active = book.impact;
    nodePositions = active.nodes;
    probe = 4 * active.n + 2;
    index = nearest(active.x, 0.0028);
    factor = maxScale = 1;
    view = [0.44, 0.52];
    anchor = Math.max(...active.v.map(amp));
  } else if (k === "bar") {
    active = book.bar;
    nodePositions = active.nodes;
    probe = nodePositions.length - 1;
    index = nearest(active.x, active.period / 4);
    factor = 800;
    maxScale = 1500;
    view = [0.5, 0.47];
  } else if (k === "sbh") {
    closeup = false;
    active = book.sbh;
    unpackPressure(active);
    sectionMode = "cut";
    cutDepth = 0;
    setSection(false);
    index = active.peak;
    const [r, i] = volumePressure(active, part, index, probe);
    angle = -Math.atan2(i, r);
    factor = 0;
    maxScale = 1;
    anchor = active.maximum;
    view = [0.17, 1.08];
  } else {
    active = book[k];
    nodePositions = active.xy.map((v) => [...v, 0]);
    probe = active.tip ?? active.exit;
    index = active.peak ?? nearest(active.x, 750);
    factor = 0;
    maxScale = 1;
    view = k === "muffler" ? [0.21, 1.08] : [0.23, 1.08];
    if (k === "muffler") {
      const [re, im] = active.p[index][probe];
      angle = -Math.atan2(im, re);
      anchor = Math.max(
        ...active.p.map((row) => Math.max(...row.map((z) => Math.hypot(...z)))),
      );
    }
  }
  if (same) {
    ({ index, probe, angle, zoom, panX, panY, az, el, factor } = previous);
  } else autoScale = kind === "sweep";
  $("adapt").checked = autoScale;
  $("adapt").parentElement.hidden = kind !== "sweep";
  axis = isMode()
    ? nodePositions.map((r, i) => i + 1)
    : job
      ? dyn().x
      : active.x;
  params = {
    length:
      kind === "buckling"
        ? 1000
        : isMass()
          ? 2
          : kind === "duct"
            ? 0.9
            : kind === "impact"
              ? 0.82
              : 1,
  };
  center = [
    isMass() ? 1.04 : params.length / 2,
    kind === "muffler"
      ? -0.075
      : acoustic()
        ? 0.06
        : kind === "impact"
          ? 0.04
          : kind === "bar"
            ? 0.03
            : 0,
    kind === "impact"
      ? 0.04
      : kind === "bar"
        ? 0.03
        : kind === "muffler"
          ? -0.015
          : 0,
  ];
  if (k === "sbh") {
    params.length = active.length;
    center = [active.length / 2, -0.062, 0];
  }
  full = false;
  plate = false;
  field = 4; // shared renderer reads scalar at row[7]
  $("ghost").checked = kind === "buckling" || kind === "bar";
  mode = $("ghost").checked ? 2 : 1;
  $("wire").checked = !isMass() && !acoustic() && k !== "impact";
  $("level").min = isMass() && isMode() ? 1 : 0;
  $("level").max = axis.length - 1;
  $("level").value = index;
  $("slider").max = maxScale;
  $("slider").step = maxScale < 2 ? 0.001 : kind === "sweep" ? 0.01 : 1;
  $("factor").value = $("slider").value = factor;
  $("palette").selectedIndex =
    k === "sbh" ? 0 : acoustic() || k === "impact" ? 2 : 0;
  $("metric").innerHTML = "";
  labels();
  construct();
  readSample();
  if (!same) fitResponse(view);
  update();
  put("busy", "");
  document.body.dataset.ready = kind;
}

function fitResponse(view) {
  if (!mesh) return;
  if (view) [az, el] = view;
  panX = panY = 0;
  zoom = Math.min(
    canvas.clientWidth * (isMass() ? 0.68 : 0.77),
    canvas.clientHeight * (isMass() ? 1.28 : 1.48),
  );
  if (kind === "sbh") {
    center = [active.length / 2, closeup ? -0.094 : -0.062, 0];
    zoom = Math.min(
      canvas.clientWidth * (closeup ? 1.44 : 0.79),
      canvas.clientHeight * (closeup ? 2.22 : 1.27),
    );
  }
  draw();
}

function selectNode(point) {
  if (!point || point[0] < 1 || (isMass() && point[0] === 1)) return;
  probe = point[0] - 1;
  if (kind === "sbh") volumeOptions();
  $("field").value = probe;
  if (isMode()) index = probe;
  update();
}

function seek(i) {
  i = Math.max(+$("level").min, Math.min(axis.length - 1, i));
  if (isTime()) {
    pause();
    clock = axis[i];
  }
  index = i;
  if (isMode()) {
    probe = i;
    $("field").value = probe;
  }
  update(false);
}

function pause() {
  running = false;
  cancelAnimationFrame(playingFrame);
  put("play", "▶");
}

function toggle() {
  if (running) return pause();
  if ((kind === "muffler" || kind === "sbh") && choice) {
    choice = 0;
    labels();
    update();
  }
  running = true;
  put("play", "Ⅱ");
  clock = index === axis.length - 1 ? 0 : axis[index];
  lastTick = performance.now();
  function step(now) {
    if (!running) return;
    const dt = Math.min(0.12, (now - lastTick) / 1000) * +$("axis").value;
    lastTick = now;
    if (isTime()) {
      clock += (dt * axis.at(-1)) / 10;
      if (clock > axis.at(-1)) {
        clock = axis.at(-1);
        pause();
      }
      index = nearest(axis, clock);
    } else angle = (angle + (dt * TAU) / 3 + TAU) % TAU;
    update(false);
    if (running) playingFrame = requestAnimationFrame(step);
  }
  playingFrame = requestAnimationFrame(step);
}

function readSample() {
  const zero = [0, 0, 0];
  const x = (v) => [v, 0, 0];
  if (isMode()) {
    const v =
      kind === "modal"
        ? [zero, ...book.metrics.modes[choice].vector.map(x)]
        : active.modes[choice].shape;
    const norm = Math.max(...v.map((row) => Math.hypot(...row)));
    const component = kind === "modal" ? 0 : choice + 1;
    deformation = v.map((row) => row.map((r) => (r * Math.cos(angle)) / norm));
    sampleValue = deformation.map((row) => row[component]);
    extrema = 1;
    unit = ["φₓ", "φᵧ", "φz"][component] + " · " + t("归一化|normalized");
  } else if (kind === "sbh") {
    sampleValue = volumeSample(active, part, index, choice, angle);
    deformation = nodePositions.map(() => zero);
    unit = choice ? "|p| · Pa" : "p · Pa";
    extrema = anchor;
  } else if (acoustic()) {
    sampleValue = active.p[index].map(([r, i]) =>
      choice ? Math.hypot(r, i) : signal(r, i),
    );
    deformation = nodePositions.map(() => zero);
    unit = choice ? "|p| · Pa" : "p · Pa";
    extrema = kind === "muffler" ? anchor : 1.001;
  } else if (kind === "impact") {
    deformation = active.u[index].map(x);
    sampleValue = choice
      ? active.u[index].map((v) => v * 1000)
      : active.v[index];
    unit = choice ? "U1 · mm" : "V1 · m/s";
    extrema = choice ? active.limit : anchor;
  } else if (kind === "bar") {
    deformation = active.u[index].map(x);
    sampleValue = active.u[index].map((v) => v * 1000);
    unit = "U1 · mm";
    extrema = (active.period / TAU) * 1000 * 1.001;
  } else {
    const y = dyn().real[index].map((v, i) =>
      isTime() ? v : signal(v, dyn().imag[index][i]),
    );
    deformation = [zero, ...y.map(x)];
    sampleValue = deformation.map((v) => 1000 * v[0]);
    unit = "T1 · mm";
    extrema =
      kind === "sweep"
        ? 1000 *
          Math.max(
            ...dyn().real[index].map((v, i) =>
              Math.hypot(v, dyn().imag[index][i]),
            ),
          )
        : anchor;
  }
  if (kind === "sweep" && autoScale) {
    $("slider").value = Math.min(800, Math.round(14000 / extrema) / 100);
    $("factor").value = $("slider").value;
  }
  const range = extrema;
  for (const a of mesh.points) {
    const n = a[0] - 1;
    if (n >= 0) {
      [a[4], a[5], a[6]] = deformation[n];
      a[7] = sampleValue[n];
    } else {
      const [i, j, f] = a[8];
      a[4] = deformation[i][0] * (1 - f) + deformation[j][0] * f;
    }
  }
  colorize();
  low = acoustic() && choice ? 0 : -range;
  high = range;
}

function update(rebuild = true) {
  readSample();
  $("level").value = index;
  put(
    "levelText",
    isMode()
      ? "N" + (index + 1)
      : rods()
        ? num(axis[index] * 1000, 5) + " ms"
        : axis[index].toFixed(isTime() ? 5 : 2) + (isTime() ? " s" : " Hz"),
  );
  showReading();
  if (kind === "sbh")
    $("proof")
      .querySelectorAll("[data-index]")
      .forEach((b) => b.classList.toggle("active", +b.dataset.index === index));
  if (rebuild) buildChart();
  chart();
  draw();
}

function showProof() {
  let list = [],
    buttons = "";
  const btn = (i, txt) => '<button data-index="' + i + '">' + txt + "</button>";
  if (kind === "buckling") {
    const m = active.modes[choice];
    list = [
      ["Euler", num(m.euler_N, 8) + " N"],
      ["偏差|Error", pct(m.relative_error)],
      ["MAC", num(m.mac)],
      ["左端反力|Reaction", active.reaction_N + " N"],
      ["ΔL", num(active.shortening_mm) + " mm"],
    ];
  } else if (kind === "modal") {
    const m = book.metrics.modes[choice];
    list = [
      ["理论频率|Theory", num(m.theory_hz, 7) + " Hz"],
      ["MAC", num(m.mac)],
      ["N2 · T1", m.vector[0]],
      ["N3 · T1", m.vector[1]],
    ];
  } else if (kind === "sweep") {
    list = [
      ["Δf", "0.02 Hz"],
      ["相位误差|Phase error", num(metric().max_phase_error_deg, 3) + "°"],
      ["108 ↔ 111 · L2", pct(book.metrics.f108_vs_f111)],
    ];
    buttons = metric()
      .peaks.map((p, i) =>
        btn(
          nearest(axis, p.hz),
          t("峰 |Peak ") +
            (i + 1) +
            " · " +
            p.hz +
            "<small>" +
            num(p.amplitude_m * 1000, 5) +
            " mm</small>",
        ),
      )
      .join("");
  } else if (kind === "pulse") {
    list = [
      ["Δt", "0.25 ms"],
      ["全程 L2|L2 error", pct(metric().relative_l2)],
      ["衰减率|Decay", num(metric().decay_per_s) + " s⁻¹"],
      ["理论|Theory", num(metric().theory_per_s) + " s⁻¹"],
    ];
    buttons =
      btn(
        nearest(axis, metric().peak_time_s),
        t("响应峰|Peak") + "<small>" + metric().peak_time_s + " s</small>",
      ) +
      btn(nearest(axis, 0.01), t("载荷峰|Force peak") + "<small>10 N</small>");
  } else if (kind === "impact") {
    list = [
      ["冲量|Impulse", num(active.impulse, 6) + " N·s"],
      ["冲量与 Δp 偏差|Impulse vs Δp", pct(active.closure)],
      ["能量漂移|Energy drift", pct(active.drift)],
      ["回弹速度|Rebound", num(active.right.at(-1), 5) + " m/s"],
    ];
    buttons =
      btn(
        active.start,
        t("接触|Contact") +
          "<small>" +
          num(1000 * axis[active.start], 5) +
          " ms</small>",
      ) +
      btn(
        active.stop + 1,
        t("分离|Separation") +
          "<small>" +
          num(1000 * axis[active.stop + 1], 5) +
          " ms</small>",
      );
  } else if (kind === "sbh") {
    list = [
      ["功率残差|Power residual", pct(active.balance)],
      ["双测点偏差|Two-probe Δ", num(active.probeError, 3) + " dB"],
      ["网格最大差|Max mesh Δ", num(active.delta, 3) + " dB"],
    ];
    buttons = active.peaks
      .map((i) =>
        btn(i, axis[i] + " Hz<small>" + num(active.tl[i], 4) + " dB</small>"),
      )
      .join("");
  } else if (kind === "muffler") {
    list = [
      ["λ/4 估计|λ/4 estimate", active.ideal + " Hz"],
      ["功率残差|Power residual", num(active.balance, 3)],
      ["双测点偏差|Two-probe Δ", num(active.probeError, 3) + " dB"],
      ["最大 ΔT 幅值|Max ΔT amplitude", num(active.delta, 3)],
      [
        "峰高差|Peak Δ",
        num(
          Math.abs(active.tl[active.peak] - active.midTL[active.midPeak]),
          3,
        ) + " dB",
      ],
    ];
    buttons =
      btn(
        active.peak,
        t("采样峰|Peak bin") + "<small>" + axis[active.peak] + " Hz</small>",
      ) + btn(nearest(axis, 200), t("通带|Passband") + "<small>200 Hz</small>");
  } else if (kind === "bar") {
    list = [
      ["周期|Period", num(active.period * 1000) + " ms"],
      ["16 · U1", pct(active.coarseError)],
      ["32 · U1", pct(active.error)],
      ["能量漂移|Energy drift", pct(active.drift)],
    ];
  } else {
    list = [
      ["采样点|Samples", active.xy.length],
      ["最大复压差|Max Δp", num(Math.max(...active.errors), 4) + " Pa"],
      ["粗网格|Coarse", num(active.coarseError, 4) + " Pa"],
    ];
  }
  $("proof").innerHTML =
    '<div class="check">✓ ' +
    (kind === "muffler"
      ? t("功率平衡通过|Power balanced") +
        '<b class="caution">' +
        t("峰高未收敛|Peak unresolved") +
        "</b>"
      : kind === "sbh"
        ? t("功率已复核 · 离散峰|Power checked · sampled peaks")
        : t("基准复核通过|Benchmark verified")) +
    "</div>" +
    pairList(list) +
    (buttons ? '<div class="results">' + buttons + "</div>" : "");
}

function showReading() {
  let main, subtitle, u, list;
  if (kind === "buckling") {
    const m = active.modes[choice];
    subtitle = t("临界力|Critical load");
    main = num(m.critical_N, 7);
    u = "N";
    list = [
      ["λ", m.factor],
      ["N" + (probe + 1) + " · φ", num(sampleValue[probe])],
    ];
  } else if (kind === "modal") {
    subtitle = t("固有频率|Natural frequency");
    main = book.metrics.modes[choice].hz;
    u = "Hz";
    list = [
      ["N" + (probe + 1) + " · φₓ", num(sampleValue[probe])],
      ["相位|Cycle", num(((angle / TAU) * 360 + 360) % 360, 4) + "°"],
    ];
  } else if (kind === "impact") {
    subtitle = t("接触力|Contact force");
    main = num(active.force[index] / 1000, 6);
    u = "kN";
    list = [
      ["间隙|Gap", num(active.gap[index] * 1000, 4) + " mm"],
      [
        "N" + (probe + 1) + " · U1",
        num(active.u[index][probe] * 1000, 5) + " mm",
      ],
      ["V1", num(active.v[index][probe], 5) + " m/s"],
    ];
  } else if (kind === "sbh") {
    const [re, im] = volumePressure(active, part, index, probe);
    subtitle = t("透射损失|Transmission loss");
    main = num(active.tl[index], 5);
    u = "dB";
    list = [
      [
        volumeLabel(probe) + t(" · 幅值| · Amp"),
        num(Math.hypot(re, im), 5) + " Pa",
      ],
      ["相位|Phase", num(degrees(re, im), 4) + "°"],
      [t("壁面耗散|Wall loss"), pct(active.loss[index])],
    ];
    const metricName = $("metric").value;
    if (metricName === "plain")
      list.push(["无环支管|Plain", num(active.plainTL[index], 5) + " dB"]);
    if (metricName === "compare")
      list.push(["中网格|Medium", num(active.midTL[index], 5) + " dB"]);
    if (metricName === "power")
      list.push([
        "反射 / 透射|Refl / Trans",
        pct(active.reflected[index]) + " / " + pct(active.transmitted[index]),
      ]);
    if (!choice) list.push(["p(t)", num(sampleValue[probe], 4) + " Pa"]);
  } else if (kind === "muffler") {
    const [re, im] = active.p[index][probe];
    subtitle = t("透射损失|Transmission loss");
    main = num(active.tl[index], 6);
    u = "dB";
    list = [
      [
        "P" + (probe + 1) + t(" · 幅值| · Amp"),
        num(Math.hypot(re, im), 5) + " Pa",
      ],
      ["相位|Phase", num(degrees(re, im), 5) + "°"],
      [
        choice ? "Re / Im" : "p(t)",
        choice
          ? num(re, 4) + " / " + num(im, 4)
          : num(sampleValue[probe], 5) + " Pa",
      ],
    ];
    if ($("metric").value === "compare")
      list.push([
        active.midElements + t(" 单元 · TL| elements · TL"),
        num(active.midTL[index], 5) + " dB",
      ]);
  } else if (kind === "sweep" || acoustic()) {
    const [re, im] = acoustic()
      ? active.p[index][probe]
      : [
          dyn().real[index][selectedPoint()] * 1000,
          dyn().imag[index][selectedPoint()] * 1000,
        ];
    subtitle = t(
      acoustic() ? "声压幅值|Pressure amplitude" : "位移幅值|Amplitude",
    );
    main = num(Math.hypot(re, im));
    u = acoustic() ? "Pa" : "mm";
    list = [
      ["Re / Im", num(re, 4) + " / " + num(im, 4)],
      ["相位|Phase", num(degrees(re, im), 5) + "°"],
      ["瞬时|Instant", num(sampleValue[probe], 5) + " " + u],
    ];
  } else {
    subtitle = t("轴向位移|Axial displacement");
    main = num(sampleValue[probe]);
    u = "mm";
    list =
      kind === "bar"
        ? [
            ["V1", num(active.v[index][probe], 4) + " m/s"],
            ["ALLKE", num(active.energy.ALLKE[index], 5) + " J"],
            ["ALLIE", num(active.energy.ALLIE[index], 5) + " J"],
          ]
        : [
            [
              "Fₓ",
              num(Math.max(0, 10 - Math.abs(axis[index] - 0.01) * 1000), 4) +
                " N",
            ],
            ["N3 · max", num(metric().peak_m * 1000) + " mm"],
          ];
  }
  $("reading").innerHTML =
    '<div class="hero">' +
    subtitle +
    "<span>" +
    (kind === "impact"
      ? num(axis[index] * 1000, 4) + " ms"
      : kind === "muffler" || kind === "sbh"
        ? axis[index] + " Hz"
        : (acoustic() ? "P" : "N") + (probe + 1)) +
    '</span><div class="highlight">' +
    main +
    "<small>" +
    u +
    "</small></div></div>" +
    pairList(list);
}

/* Field triangles retain the nearest source node id. Mechanical symbols use
   separate neutral draw calls, so connectors never acquire invented results. */
let hardware;
function construct() {
  const points = [],
    tri = [],
    lines = [],
    faces = [],
    owner = [];
  const parts = new Map();
  function point(x, y, z, node) {
    points.push([
      Array.isArray(node) ? 0 : node + 1,
      x,
      y,
      z,
      0,
      0,
      0,
      0,
      node,
    ]);
    return points.length - 1;
  }
  function face(ids, ink, shade) {
    const indices = [ids[0], ids[1], ids[2]];
    if (ids.length === 4) indices.push(ids[0], ids[2], ids[3]);
    if (!ink) {
      tri.push(...indices);
      for (let j = 0; j < indices.length; j += 3) owner.push(faces.length);
      faces.push({ ids });
      for (let j = 0; j < ids.length; j++)
        lines.push(ids[j], ids[(j + 1) % ids.length]);
    }
    if (ink || shade) {
      const k = ink || shade;
      if (!parts.has(k)) parts.set(k, []);
      parts.get(k).push(...indices);
    }
  }
  function sides(a, b, ink) {
    for (let i = 0; i < a.length; i++) {
      const j = (i + 1) % a.length;
      face([a[i], a[j], b[j], b[i]], ink, ["shadow", "edge", null, "shade"][i]);
    }
  }
  function section(x, y, z, h, d, node) {
    return [
      [-1, -1],
      [1, -1],
      [1, 1],
      [-1, 1],
    ].map(([a, b]) => point(x, y + (a * h) / 2, z + (b * d) / 2, node));
  }
  function box(x, y, z, w, h, d, node, ink) {
    const a = section(x - w / 2, y, z, h, d, node),
      b = section(x + w / 2, y, z, h, d, node);
    sides(a, b, ink);
    face(a, ink, "shade");
    face(b, ink, "shadow");
  }
  function coil(i, y, z) {
    let previous;
    for (let k = 0; k <= 144; k++) {
      const f = k / 144,
        a = TAU * 9 * f,
        r = k === 0 || k === 144 ? 0 : 0.057;
      const start = i + (i ? 0.166 : 0.06),
        end = i + 0.834;
      const ids = [];
      for (let j = 0; j < 6; j++) {
        const b = (TAU * j) / 6,
          d = r + 0.009 * Math.cos(b);
        ids.push(
          point(
            start + (end - start) * f + 0.009 * Math.sin(b),
            y + d * Math.cos(a),
            z + d * Math.sin(a),
            [i, i + 1, f],
          ),
        );
      }
      if (previous)
        for (let j = 0; j < 6; j++) {
          const h = (j + 1) % 6;
          face(
            [previous[j], previous[h], ids[h], ids[j]],
            j < 2 ? "steel" : j < 4 ? "grey" : "shine",
          );
        }
      previous = ids;
    }
  }
  if (isMass()) {
    for (let i of [1, 2]) box(i, 0, 0, 0.332, 0.34, 0.36, i);
    box(0, 0, 0, 0.12, 0.46, 0.59, [0, 0, 0], "grey");
    for (let j = -3; j <= 3; j++)
      box(0.062, 0, j * 0.079, 0.009, 0.45, 0.011, [0, 0, 0], "steel");
    for (let i of [0, 1]) {
      coil(i, 0, kind === "modal" ? 0 : 0.087);
      if (kind !== "modal") {
        box(i + 0.45, 0, -0.095, 0.77, 0.034, 0.034, [i, i + 1, 0.48], "steel");
        box(i + 0.35, 0, -0.095, 0.43, 0.09, 0.095, [i, i + 1, 0.22], "grey");
        box(
          i + 0.355,
          -0.047,
          -0.073,
          0.39,
          0.004,
          0.011,
          [i, i + 1, 0.26],
          "shine",
        );
        box(i + 0.61, 0, -0.095, 0.04, 0.105, 0.105, [i, i + 1, 0.52], "steel");
        box(
          i + 0.724,
          0,
          -0.095,
          0.234,
          0.026,
          0.026,
          [i, i + 1, 0.92],
          "steel",
        );
      }
    }
    if (kind === "pulse")
      anchor = 1000 * Math.max(...dyn().real.flat().map(Math.abs));
  } else if (kind === "buckling") {
    const rings = nodePositions.map(([x, y, z], i) =>
      section(x, y, z, 10, 15, i),
    );
    rings.slice(1).forEach((r, i) => sides(rings[i], r));
    face(rings[0]);
    face(rings.at(-1));
  } else if (rods()) {
    nodePositions.forEach((v, i) => point(...v, i));
    active.cells.forEach((cell, i) => {
      const a = cell.slice(0, 4),
        b = cell.slice(4);
      if (i % active.n === 0) face(a);
      sides(a, b);
      if ((i + 1) % active.n === 0) face(b);
    });
  } else if (kind === "sbh") {
    nodePositions.forEach((v, i) => point(...v, i));
    for (const [ids, shade] of part.faces) face(ids, null, shade);
    if (sectionMode !== "full") {
      // Neutral cut faces depict solid annuli and never enter the pressure buffer.
      const z = cutDepth / 1000,
        outer = Math.sqrt(Math.max(0, active.radius ** 2 - z * z));
      const x = active.length / 2;
      active.bores.forEach((bore, i) => {
        const inner = Math.sqrt(Math.max(0, bore ** 2 - z * z));
        if (outer <= inner) return;
        const y = -active.pitch * (i + 1);
        for (const sign of [-1, 1]) {
          const a = x + sign * inner,
            b = x + sign * outer;
          const ids = [
            [a, y],
            [b, y],
            [b, y + active.thick],
            [a, y + active.thick],
          ].map(([px, py]) => point(px, py, z, [0, 0, 0]));
          face(ids, "baffle");
        }
      });
    }
  } else {
    nodePositions.forEach((v, i) => point(...v, i));
    active.triangles.forEach((ids) => face(ids));
    if (kind === "muffler") {
      // Extrude only exterior edges. Both layers reference the same 2-D pressure.
      const edges = new Map(),
        n = nodePositions.length;
      nodePositions.forEach(([x, y], i) => point(x, y, -0.03, i));
      for (const triangle of active.triangles) {
        face(triangle.map((i) => i + n).reverse());
        triangle.forEach((a, k) => {
          const b = triangle[(k + 1) % 3],
            id = Math.min(a, b) * n + Math.max(a, b);
          if (edges.has(id)) edges.delete(id);
          else edges.set(id, [a, b]);
        });
      }
      for (const [a, b] of edges.values())
        face([a, b, b + n, a + n], null, "shade");
    }
  }
  mesh = { points, tri, lines, faces, owner };
  const indices = tri.slice();
  hardware = [];
  for (const [name, ids] of parts) {
    hardware.push([name, indices.length * 4, ids.length]);
    indices.push(...ids);
  }
  for (const [i, a] of [
    [1, indices],
    [2, lines],
  ]) {
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers[i]);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(a), gl.STATIC_DRAW);
  }
}
function overlay(w, h, ratio, light) {
  const coats = {
    baffle: light ? [0.27, 0.34, 0.42, 1] : [0.7, 0.76, 0.83, 1],
    shadow: [0.04, 0.12, 0.21, 0.26],
    shade: [0.07, 0.16, 0.26, 0.14],
    edge: [0.99, 1, 1, 0.16],
    steel: light ? [0.32, 0.44, 0.54, 1] : [0.61, 0.74, 0.82, 1],
    grey: light ? [0.56, 0.67, 0.75, 1] : [0.28, 0.4, 0.53, 1],
    shine: light ? [0.7, 0.78, 0.86, 1] : [0.82, 0.91, 0.98, 1],
  };
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers[1]);
  gl.uniform1f(loc("scale"), scale);
  for (const [label, offset, length] of hardware) {
    gl.uniform4fv(loc("ink"), coats[label]);
    gl.drawElements(gl.TRIANGLES, length, gl.UNSIGNED_INT, offset);
  }
  const hud = $("hud");
  if (hud.width !== canvas.width || hud.height !== canvas.height) {
    hud.width = canvas.width;
    hud.height = canvas.height;
  }
  const g = hud.getContext("2d");
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, w, h);
  const compact = w < 540,
    ink = light ? "#233c57" : "#dfebfa",
    muted = light ? "#536984" : "#9db3cd";
  const accent = light ? "#007369" : "#52e0c9",
    bg = light ? "#ffffffea" : "#142132eb";
  g.lineWidth = 1.35;
  const font =
    (compact ? "11" : "12") + "px Segoe UI, Microsoft YaHei, sans-serif";
  function text(x, y, s, c = ink, align = "left", bold = false) {
    g.textAlign = align;
    g.font = (bold ? "600 " : "") + font;
    g.fillStyle = c;
    g.fillText(s, x, y);
  }
  function line(x, y, a, b, color) {
    g.strokeStyle = color;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(a, b);
    g.stroke();
  }
  function nodePoint(n, k = scale) {
    return project([n + 1, ...nodePositions[n], ...deformation[n]], k);
  }
  function tag(i, txt, dy, c = ink, avoid) {
    const [x, y] = nodePoint(i);
    if (avoid?.length) g.font = "600 " + font;
    const width = g.measureText(txt).width + 22;
    // Reserve a stable width while the pressure varies during playback.
    const half = avoid?.length ? Math.max(76, width / 2) : width / 2;
    let q = Math.max(half + 4, Math.min(w - half - 4, x)),
      r = Math.max(78, Math.min(h - 65, y + dy));
    if (avoid?.length) {
      const side = half + 72;
      const candidates = [
        [q, r],
        [q, r + Math.sign(dy) * 54],
        [x + side, y + dy * 1.7],
        [x - side, y + dy * 1.7],
        [q, y - dy],
        [x + side, y - dy],
        [x - side, y - dy],
      ];
      const clear = ([cx, cy], leader) =>
        cx >= half + 4 &&
        cx <= w - half - 4 &&
        cy >= 78 &&
        cy <= h - 65 &&
        (Math.abs(cy - y) > 20 || Math.abs(cx - x) > half) &&
        avoid.every(({ left, right, top, bottom }) => {
          const boxClear =
            cx + half < left ||
            cx - half > right ||
            cy + 7 < top ||
            cy - 14 > bottom;
          if (!boxClear || !leader) return boxClear;
          return (
            Math.max(x, cx) < left ||
            Math.min(x, cx) > right ||
            Math.max(y, cy) < top ||
            Math.min(y, cy) > bottom
          );
        });
      const best =
        candidates.find((p) => clear(p, true)) ??
        candidates.find((p) => clear(p, false));
      if (best) [q, r] = best;
    }
    line(x, y, q, r, c);
    g.beginPath();
    g.arc(x, y, 3.5, 0, TAU);
    g.fillStyle = c;
    g.fill();
    g.fillStyle = bg;
    g.fillRect(q - width / 2, r - 14, width, 21);
    text(q, r + 1, txt, c, "center", true);
  }
  if ($("marks").checked) {
    if (isMass()) {
      tag(0, t("固定|Fixed"), -h * 0.205, muted);
      for (let i of [1, 2])
        tag(
          i,
          "N" + (i + 1) + " · 1 kg",
          -h * 0.205,
          probe === i ? accent : ink,
        );
      if (kind !== "modal") {
        const [x, y] = nodePoint(2);
        text(
          Math.min(x, w - 54),
          y + h * 0.2,
          kind === "sweep" ? "Fₓ · 10 N" : "Fₓ(t) · Δ20 ms",
          "#dd873c",
          "center",
          true,
        );
      }
    } else if (kind === "buckling") {
      tag(0, t("铰支|Pin"), 42, muted);
      tag(level, "−1 kN", -41, "#e99442");
      tag(probe, "N" + (probe + 1), -38, accent);
    } else if (kind === "impact") {
      const mid = 4 * (active.n + 1);
      // Trace the visible edges of each end face, including at zero clearance.
      for (const start of [mid - 4, mid]) {
        const corners = [0, 1, 2, 3].map((i) => nodePoint(start + i));
        const depths = corners.map((c) => c[2]);
        const back = depths.indexOf(Math.min(...depths));
        const [a, b, c] = [1, 2, 3].map((j) => corners[(back + j) % 4]);
        const stroke = active.force[index] > 0 ? "#e99442" : muted;
        line(a[0], a[1], b[0], b[1], stroke);
        line(c[0], c[1], b[0], b[1], stroke);
      }
      if (!compact) {
        tag(active.n + 2, "A   " + num(active.left[index], 3) + " m/s", -66);
        tag(
          mid + 3 * active.n + 2,
          "B   " + num(active.right[index], 3) + " m/s",
          -66,
        );
      }
      tag(probe, "N" + (probe + 1), 95, accent);
      if (!compact)
        tag(
          mid + 2,
          active.force[index] > 0
            ? num(active.force[index] / 1000, 4) + " kN"
            : t("间隙 |Gap ") + num(active.gap[index] * 1000, 3) + " mm",
          -74,
          "#e99442",
        );
    } else if (kind === "sbh") {
      if (!compact && !closeup && sectionMode !== "plane") {
        const upstream = project([0, 0, 0.03, 0, 0, 0, 0]);
        const downstream = project([0, active.length, 0.03, 0, 0, 0, 0]);
        text(
          upstream[0],
          Math.max(72, upstream[1] - 64),
          t("入射 →|Inlet →"),
          muted,
          "center",
          true,
        );
        text(
          downstream[0],
          Math.max(72, downstream[1] - 64),
          t("透射 →|Outlet →"),
          muted,
          "center",
          true,
        );
      }
      const dimensions = [];
      if (!compact && sectionMode !== "full") {
        for (const [id, dir] of [
          [0, -1],
          [active.bores.length - 1, 1],
        ]) {
          const bore = active.bores[id],
            z = cutDepth / 1000;
          // At tangency the opening has zero width. Off axis a chord is
          // visible, so distinguish the nominal diameter from the chord.
          if (bore - Math.abs(z) <= 1e-12) continue;
          const r = Math.sqrt(bore ** 2 - z ** 2);
          const label =
            (z ? t("名义 |Nom. ") : "") + "Ø" + num(bore * 2000, 4) + " mm";
          const [x, y] = project([
            0,
            active.length / 2 + dir * r,
            -(id + 1) * active.pitch + active.thick / 2,
            z,
            0,
            0,
            0,
          ]);
          g.font = "600 " + font;
          const width = g.measureText(label).width;
          const px = x + 82 * dir,
            py = y - 16 * dir;
          const left = dir === 1 ? px : px - width;
          if (py < 74 || py > h - 72 || left < 8 || left + width > w - 8)
            continue;
          line(x, y, px - 22 * dir, py, muted);
          line(px - 22 * dir, py, px - 6 * dir, py, muted);
          g.fillStyle = bg;
          g.fillRect(left - 4, py - 9, width + 8, 18);
          text(px, py + 4, label, ink, dir === 1 ? "left" : "right", true);
          dimensions.push({
            left: left - 10,
            right: left + width + 10,
            top: py - 14,
            bottom: py + 14,
          });
        }
      }
      const v = nodePositions[probe];
      const reading = choice
        ? Math.hypot(...volumePressure(active, part, index, probe))
        : sampleValue[probe];
      if (
        !closeup ||
        (nodePoint(probe)[1] < h - 62 && nodePoint(probe)[1] > 72)
      )
        tag(
          probe,
          volumeLabel(probe) + " · " + num(reading, 4) + " Pa",
          v[1] < -0.01 ? 46 : -75,
          accent,
          dimensions,
        );
      if (!compact) {
        const xyz = v.map((a) => num(a * 1000, 4)).join("  /  ");
        text(
          24,
          h - 93,
          volumeLabel(probe) +
            "  ·  " +
            t(
              probe < active.xyz.length
                ? "网格顶点|Mesh vertex"
                : "剖面插值|Slice interpolation",
            ),
          accent,
        );
        text(24, h - 73, xyz + "  mm", muted);
      }
    } else if (kind === "muffler") {
      if (!compact) {
        if (probe !== active.inlet) tag(active.inlet, t("入射 →|Inlet →"), -55);
        if (probe !== active.exit) tag(active.exit, t("透射 →|Outlet →"), -55);
      }
      tag(
        probe,
        "P" +
          (probe + 1) +
          " · " +
          num(Math.hypot(...active.p[index][probe]), 4) +
          " Pa",
        nodePositions[probe][1] < -0.01 ||
          Math.abs(nodePositions[probe][0] - 0.5) > 0.4
          ? 48
          : -70,
        accent,
      );
    } else if (kind === "bar") {
      tag(0, t("固定|Fixed"), 48, muted);
      tag(probe, "N" + (probe + 1), -48, accent);
    } else tag(probe, "P" + (probe + 1), -55, accent);
  }
  const left = compact ? 16 : 24,
    width = Math.min(w * 0.42, 230),
    y = h - 38;
  const grad = g.createLinearGradient(left, 0, left + width, 0);
  colors.forEach((c, i) => grad.addColorStop(i / 5, "#" + c));
  g.fillStyle = grad;
  g.fillRect(left, y, width, 6);
  text(left, y - 9, unit, ink, "left", true);
  text(left, y + 22, num(low, 4), muted);
  text(left + width / 2, y + 22, num((low + high) / 2, 4), muted, "center");
  text(left + width, y + 22, num(high, 4), muted, "right");
  for (let i = 0; i < 3; i++) {
    const x = w - 51,
      y = compact ? 90 : 66;
    const a = cam[0][i],
      b = -cam[1][i],
      c = ["#e36b65", "#41bf87", "#529ce4"][i];
    line(x, y, x + 25 * a, y + 25 * b, c);
    text(x + 35 * a, y + 35 * b + 4, "XYZ"[i], c, "center", true);
  }
  const stamp = isMode()
    ? t("示意振幅 |Display ") + scale + (kind === "buckling" ? " mm" : " m")
    : acoustic()
      ? kind === "sbh"
        ? sectionMode === "full"
          ? t("三维声场|3D pressure")
          : "3D · Z = " + cutDepth + " mm"
        : kind === "muffler"
          ? t("二维声场 · 拉伸示意|2D field · extruded")
          : t("复声压 · 二维|Complex pressure · 2D")
      : kind === "impact"
        ? t("真实比例 · ×1|True scale · ×1")
        : t("位移放大 |Displacement ×") + (en ? "" : "×") + scale;
  text(w - left, h - 40, stamp, ink, "right", true);
  text(
    w - left,
    h - 17,
    isTime()
      ? $("levelText").textContent
      : (isMode() ? t("示意周期|Illustration") : $("levelText").textContent) +
          " · " +
          (acoustic() && choice
            ? "|p|"
            : Math.round(((angle / TAU) * 360 + 360) % 360) + "°"),
    muted,
    "right",
  );
  if (!compact) {
    text(
      left,
      29,
      job ? "SOL " + job.slice(1) : names[kind][1],
      accent,
      "left",
      true,
    );
    text(left, 49, t(names[kind][0]), muted);
  }
}

function buildChart() {
  const metricName = $("metric").value;
  traces = [];
  const add = (name, values, secondary = false, log = false) =>
    traces.push({ name, values, secondary, log });
  if (isMode()) {
    if (kind === "modal") {
      const v = book.metrics.modes[choice].vector;
      add("φₓ  ·  N1 – N3", [0, ...v.map((x) => x / amp(v))]);
    } else {
      const v = active.modes[choice].shape.map((a) => a[choice + 1]);
      add(
        choice ? "φz" : "φy",
        v.map((x) => x / amp(v)),
      );
    }
  } else if (kind === "pulse") {
    add(
      "N2 · mm",
      dyn().real.map((r) => 1000 * r[0]),
    );
    add(
      "N3 · mm",
      dyn().real.map((r) => 1000 * r[1]),
    );
  } else if (
    kind === "sbh" &&
    ["plain", "tl", "compare", "power"].includes(metricName)
  ) {
    if (metricName === "power") {
      add(t("反射|Reflected"), active.reflected);
      add(t("透射|Transmitted"), active.transmitted);
      add(t("耗散|Wall loss"), active.loss);
    } else {
      add("SBH · TL · dB", active.tl);
      if (metricName === "plain")
        add(t("无环支管|Plain") + " · dB", active.plainTL);
      if (metricName === "compare")
        add(t("中网格|Medium") + " · dB", active.midTL);
    }
  } else if (
    kind === "muffler" &&
    ["tl", "compare", "power"].includes(metricName)
  ) {
    if (metricName === "power") {
      add(
        t("反射|Reflected") + " · R²",
        active.r.map((v) => v * v),
      );
      add(
        t("透射|Transmitted") + " · T²",
        active.t.map((v) => v * v),
      );
    } else {
      add("TL · dB · " + active.elements + t(" 单元| elements"), active.tl);
      if (metricName === "compare")
        add(
          "TL · dB · " + active.midElements + t(" 单元| elements"),
          active.midTL,
        );
    }
  } else if (rods()) {
    if (metricName === "force")
      add(
        "CNORMF · kN",
        active.force.map((v) => v / 1000),
      );
    else if (metricName === "gap")
      add(
        t("间隙|Gap") + " · mm",
        active.gap.map((v) => v * 1000),
      );
    else if (metricName === "speed") {
      add("A · m/s", active.left);
      add("B · m/s", active.right);
    } else if (metricName === "energy") {
      add("ALLKE · J", active.energy.ALLKE);
      add("ALLIE · J", active.energy.ALLIE);
    } else
      add(
        "U1 · N" + (probe + 1) + " · mm",
        active.u.map((row) => 1000 * row[probe]),
      );
  } else {
    const complex =
      kind === "sbh"
        ? axis.map((_, i) => volumePressure(active, part, i, probe))
        : acoustic()
          ? active.p.map((row) => row[probe])
          : dyn().real.map((row, i) => [
              1000 * row[selectedPoint()],
              1000 * dyn().imag[i][selectedPoint()],
            ]);
    if (metricName !== "p")
      add(
        acoustic() ? "|p| · Pa" : "|U| · mm · log",
        complex.map((a) => Math.hypot(...a)),
        false,
        kind === "sweep",
      );
    if (metricName !== "a")
      add(
        t("相位 · °|Phase · °"),
        complex.map((a) => degrees(...a)),
        metricName === "both",
      );
  }
  graph = null;
}

function scrub(x) {
  if (!chartArea) return;
  const f = (x - chartArea.l) / chartArea.w;
  seek(nearest(axis, axis[0] + (axis.at(-1) - axis[0]) * f));
}

function chart(dpr = window.devicePixelRatio) {
  const c = $("chart"),
    w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h || !traces) return;
  const light = document.body.classList.contains("light");
  const colors = light
    ? ["#007e76", "#bf5c22", "#6955bf"]
    : ["#49d9c7", "#f3ad65", "#bda1ff"];
  const line = light ? "#dce6ee" : "#2b3a4a",
    fg = light ? "#415b78" : "#a4b8d0";
  const size = w < 475 ? 10 : 11;
  function context(canvas) {
    if (
      canvas.width !== Math.round(w * dpr) ||
      canvas.height !== Math.round(h * dpr)
    ) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    const g = canvas.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.font = size + "px Segoe UI,Microsoft YaHei,sans-serif";
    return g;
  }
  const g = context(c);
  if (
    !graph ||
    graph.width !== c.width ||
    graph.height !== c.height ||
    chartArea.light !== light
  ) {
    graph = document.createElement("canvas");
    const ctx = context(graph);
    const l = 48,
      r = w - (traces.some((a) => a.secondary) ? 43 : 22),
      top = 30,
      bot = h - 23;
    const xpos = (i) =>
      l + ((r - l) * (axis[i] - axis[0])) / (axis.at(-1) - axis[0]);
    chartArea = { l, w: r - l, top, bot, xpos, light };
    ctx.fillStyle = getComputedStyle(document.body).getPropertyValue("--panel");
    ctx.fillRect(0, 0, w, h);
    const split = traces.some((a) => a.secondary);
    let tx = l;
    traces.forEach((a, j) => {
      const range = split ? a.values : traces.flatMap((b) => b.values);
      const transform = a.log
        ? (v) => Math.log10(Math.max(v, 1e-12))
        : (v) => v;
      let lo = transform(Math.min(...range)),
        hi = transform(Math.max(...range));
      const pad = (hi - lo || 1) * 0.055;
      lo -= pad;
      hi += pad;
      if (
        (kind === "impact" &&
          ["gap", "force", "energy"].includes($("metric").value)) ||
        ((kind === "muffler" || kind === "sbh") &&
          ["tl", "power", "compare", "plain", "a", "both"].includes(
            $("metric").value,
          ) &&
          !a.secondary)
      ) {
        lo = 0;
        if ($("metric").value === "power") hi = 1;
        else if (hi > 5) hi = Math.ceil(hi / 4) * 4;
      }
      a.y = (i) =>
        bot - ((bot - top) * (transform(a.values[i]) - lo)) / (hi - lo);
      ctx.fillStyle = colors[j];
      ctx.fillRect(tx, 9, 15, 2.5);
      ctx.textAlign = "left";
      ctx.fillText(a.name, tx + 21, 14);
      tx += ctx.measureText(a.name).width + 38;
      if (j === 0 || split)
        for (let k = 0; k <= 4; k++) {
          const y = bot - ((bot - top) * k) / 4,
            v = lo + ((hi - lo) * k) / 4;
          if (!j) {
            ctx.fillStyle = line;
            ctx.fillRect(l, y, r - l, 1);
          }
          ctx.textAlign = j ? "left" : "right";
          ctx.fillStyle = j ? colors[j] : fg;
          ctx.fillText(num(a.log ? 10 ** v : v, 3), j ? r + 5 : l - 5, y + 4);
        }
    });
    ctx.textAlign = "right";
    ctx.fillStyle = fg;
    ctx.fillText(
      isMode()
        ? t("节点编号|Node ID")
        : isTime()
          ? rods()
            ? "t / ms"
            : "t / s"
          : "f / Hz",
      r,
      14,
    );
    const count = Math.min(
      axis.length - 1,
      kind === "impact" || kind === "muffler" || kind === "sbh"
        ? w < 500
          ? 3
          : 6
        : w < 500
          ? 4
          : 8,
    );
    ctx.textAlign = "center";
    for (let k = 0; k <= count; k++) {
      const value = axis[0] + ((axis.at(-1) - axis[0]) * k) / count;
      if (!isMode()) {
        ctx.fillText(
          num(value * (rods() ? 1000 : 1), 4),
          l + ((r - l) * k) / count,
          bot + 16,
        );
        continue;
      }
      const i = nearest(axis, value);
      ctx.fillText(num(axis[i] * (rods() ? 1000 : 1), 4), xpos(i), bot + 16);
    }
    if (kind === "impact") {
      ctx.save();
      ctx.fillStyle = light ? "#d3831014" : "#e9aa6410";
      ctx.fillRect(
        xpos(active.start),
        top,
        xpos(active.stop) - xpos(active.start),
        bot - top,
      );
      ctx.restore();
    }
    if (kind === "muffler" && ["tl", "compare"].includes($("metric").value)) {
      const x =
        l + ((r - l) * (active.ideal - axis[0])) / (axis.at(-1) - axis[0]);
      ctx.save();
      ctx.strokeStyle = fg;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(x, top);
      ctx.lineTo(x, bot);
      ctx.stroke();
      ctx.textAlign = "left";
      ctx.fillStyle = fg;
      ctx.fillText("λ/4 · " + active.ideal + " Hz", x + 6, top + 12);
      ctx.restore();
    }
    if (
      kind === "sbh" &&
      ["tl", "compare", "plain"].includes($("metric").value)
    ) {
      ctx.fillStyle = colors[0];
      ctx.textAlign = "center";
      for (const i of active.peaks) {
        const x = xpos(i),
          y = traces[0].y(i);
        ctx.beginPath();
        ctx.arc(x, y, 3, 0, TAU);
        ctx.fill();
        if (w > 530) ctx.fillText(axis[i] + " Hz", x, y - 10);
      }
    }
    for (const [j, a] of traces.entries()) {
      ctx.strokeStyle = colors[j];
      ctx.lineWidth = 1.65;
      ctx.beginPath();
      for (let i = 0; i < axis.length; i++) {
        if (
          !i ||
          (acoustic() &&
            a.name.includes("°") &&
            Math.abs(a.values[i] - a.values[i - 1]) > 180)
        )
          ctx.moveTo(xpos(i), a.y(i));
        else ctx.lineTo(xpos(i), a.y(i));
      }
      ctx.stroke();
      if (axis.length < 45) {
        ctx.fillStyle = colors[j];
        for (let i = 0; i < axis.length; i++) {
          ctx.beginPath();
          ctx.arc(xpos(i), a.y(i), axis.length < 4 ? 4 : 2.1, 0, TAU);
          ctx.fill();
        }
      }
    }
  }
  g.drawImage(graph, 0, 0, w, h);
  const x = chartArea.xpos(index);
  g.fillStyle = fg;
  g.fillRect(x, chartArea.top - 5, 1, chartArea.bot - chartArea.top + 8);
  traces.forEach((a, j) => {
    g.beginPath();
    g.arc(x, a.y(index), 4, 0, TAU);
    g.fillStyle = colors[j];
    g.fill();
    g.lineWidth = 1.6;
    g.strokeStyle = light ? "#fff" : "#101822";
    g.stroke();
  });
}

function download() {
  const key = $("export").value;
  $("export").selectedIndex = 0;
  const save = (blob, ext) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "response-" + (job || kind) + "-" + index + ext;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 3000);
  };
  if (key === "csv") {
    const label = isMode() ? "node" : isTime() ? "time_s" : "frequency_Hz";
    const table = [
      [label, ...traces.map((a) => a.name)],
      ...axis.map((x, i) => [x, ...traces.map((a) => a.values[i])]),
    ];
    save(
      new Blob([table.map((a) => a.join(",")).join("\n")], {
        type: "text/csv",
      }),
      ".csv",
    );
    return;
  }
  const out = document.createElement("canvas");
  const scene = key === "model" ? canvas : $("chart");
  if (key === "model") draw(2);
  else chart(2);
  out.width = scene.width;
  out.height = scene.height + 66;
  const ctx = out.getContext("2d");
  ctx.fillStyle = getComputedStyle(document.body).getPropertyValue("--bg");
  ctx.fillRect(0, 0, out.width, out.height);
  ctx.drawImage(scene, 0, 66);
  ctx.fillStyle = getComputedStyle(document.body).getPropertyValue("--text");
  ctx.font = "bold 24px Segoe UI, Microsoft YaHei";
  ctx.fillText(
    "cae-lanes    /    " +
      t(names[kind][0]) +
      "    ·    " +
      (job ? "SOL " + job.slice(1) : names[kind][1]) +
      (isMode()
        ? "    ·    " + t("阶次 |Mode ") + (choice + 1)
        : "    ·    " + $("levelText").textContent),
    24,
    42,
  );
  if (key === "model") ctx.drawImage($("hud"), 0, 66);
  out.toBlob((b) => save(b, ".png"));
  draw();
  chart();
}

async function start() {
  shell();
  const reply = await fetch("response-data", {
    method: "POST",
    headers: { "X-CAE": "viewer", "Content-Type": "application/json" },
    body: "{}",
  });
  if (!reply.ok) throw Error("Unavailable");
  book = await reply.json();
  document.body.classList.toggle("light", query.get("theme") === "light");
  await openStudy(
    keyLabels().includes(query.get("case"))
      ? query.get("case")
      : keyLabels()[0],
  );
  new ResizeObserver(() => {
    fitResponse();
    chart();
  }).observe($("stage"));
}
start().catch((e) => {
  put(
    "busy",
    t(
      "响应数据不可用，请复核本地算例|Response unavailable. Verify local studies.",
    ),
  );
  console.error(e);
});
