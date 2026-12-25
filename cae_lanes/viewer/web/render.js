function $(id) {
  return document.getElementById(id);
}
// Data rows: id, xyz, U, S11 S22 S33 S12 S13 S23. CCX CPS6 order 1 2 3 12 23 31.
const canvas = $("scene"),
  gl = canvas.getContext("webgl2", {
    antialias: true,
    preserveDrawingBuffer: true,
    alpha: true,
  });
if (!gl) throw Error("WebGL 2 unavailable / 请启用硬件加速");
const prog = gl.createProgram();
function shader(type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, "#version 300 es\n" + src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS))
    throw Error(gl.getShaderInfoLog(s));
  gl.attachShader(prog, s);
  gl.deleteShader(s);
}
shader(
  gl.VERTEX_SHADER,
  `
layout(location=0) in vec3 p;
layout(location=1) in vec3 u;
layout(location=2) in float value;
uniform mat3 view;
uniform vec3 center;
uniform float scale, perspective, zoom;
uniform vec2 size,pan;
out float v;
void main(){
 vec3 a=view*(p+scale*u-center);
 float w=1.-perspective*a.z;
 gl_Position=vec4((a.xy*zoom+pan*w)*2./size,-a.z*.18,w);
 v=value;
}`,
);
shader(
  gl.FRAGMENT_SHADER,
  `
precision highp float;
in float v;
uniform vec2 range;
uniform vec3 colors[6];
uniform vec4 ink;
out vec4 color;
void main(){
 float t=clamp((v-range.x)/max(range.y-range.x,1.e-24),0.,1.)*5.;
 int i=min(4,int(t));
 color=ink.a>0.?ink:vec4(mix(colors[i],colors[i+1],t-float(i)),1.);
}`,
);
gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS))
  throw Error(gl.getProgramInfoLog(prog));
gl.useProgram(prog);
const loc = (name) => gl.getUniformLocation(prog, name),
  buffers = Array.from({ length: 3 }, () => gl.createBuffer());
const palettes = [
  ["4355ed", "118afa", "11ccde", "77df80", "ffde55", "ff553b"],
  ["482475", "38588c", "26828e", "22a884", "7ad151", "fde725"],
  ["2853bb", "6fa7ef", "d2e4fb", "fce3ca", "f78859", "bc233a"],
];
let mesh,
  rows,
  min,
  max,
  low,
  high,
  colors,
  zoom,
  az,
  el,
  panX,
  panY,
  cam,
  scale,
  aspect,
  center,
  full,
  plate,
  field,
  mode;
function reflect(n, x, y) {
  if (x === 1 && y === 1) return n;
  const a = n.slice();
  for (let i of [1, 4, 11]) a[i] *= x;
  for (let i of [2, 5, 12]) a[i] *= y;
  a[10] *= x * y;
  return a;
}
function scalar(n) {
  if (field === 0) return Math.hypot(n[4], n[5], n[6]);
  if (field === 10) return mises(n);
  return n[field + 3];
}
function shape(nodes, a, b, c) {
  const w = [
    a * (2 * a - 1),
    b * (2 * b - 1),
    c * (2 * c - 1),
    4 * a * b,
    4 * b * c,
    4 * c * a,
  ];
  const r = [0];
  for (let i = 1; i < 13; i++) {
    let v = 0;
    for (let k = 0; k < 6; k++) v += nodes[k][i] * w[k];
    r.push(v);
  }
  return r;
}
function geometry(data) {
  const points = [],
    tri = [],
    lines = [],
    owner = [],
    faces = [];
  const signs = full
    ? [
        [1, 1],
        [-1, 1],
        [1, -1],
        [-1, -1],
      ]
    : [[1, 1]];
  for (const [x, y] of signs) {
    const index = new Map();
    for (const n of data.nodes) {
      index.set(n[0], points.length);
      points.push(reflect(n, x, y));
    }
    data.faces.forEach((f, fi) => {
      const ids = f.slice(1).map((n) => index.get(n)),
        o = faces.length;
      faces.push({ fi, ids, x, y, id: f[0] });
      if (!plate) {
        const [a, b, c, d] = ids;
        tri.push(a, b, c, a, c, d);
        owner.push(o, o);
        lines.push(a, b, b, c, c, d, d, a);
        return;
      }
      // Quadratic isoparametric subdivision, sharing original mid-edge nodes.
      const ns = ids.map((i) => points[i]),
        grid = [],
        N = 4;
      for (let j = 0; j <= N; j++) {
        grid[j] = [];
        for (let i = 0; i + j <= N; i++) {
          const known = { 0: 0, 4: 1, 40: 2, 2: 3, 22: 4, 20: 5 }[10 * j + i];
          grid[j][i] =
            known === undefined
              ? points.push(shape(ns, 1 - (i + j) / N, i / N, j / N)) - 1
              : ids[known];
        }
      }
      for (let j = 0; j < N; j++)
        for (let i = 0; i + j < N; i++) {
          const a = grid[j][i],
            b = grid[j][i + 1],
            c = grid[j + 1][i];
          tri.push(a, b, c);
          owner.push(o);
          if (i + j < N - 1) {
            tri.push(b, grid[j + 1][i + 1], c);
            owner.push(o);
          }
          if (!j) lines.push(a, b);
          if (!i) lines.push(a, c);
          if (i + j === N - 1) lines.push(b, c);
        }
    });
  }
  mesh = { points, tri, owner, faces, lines };
  for (const [i, a] of [
    [1, tri],
    [2, lines],
  ]) {
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers[i]);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(a), gl.STATIC_DRAW);
  }
  colorize();
}
function colorize() {
  const arr = new Float32Array(mesh.points.length * 7);
  min = { v: Infinity };
  max = { v: -Infinity };
  mesh.points.forEach((n, i) => {
    const v = scalar(n);
    if (n[0] && v < min.v) min = { n, v };
    if (n[0] && v > max.v) max = { n, v };
    for (let k = 0; k < 6; k++) arr[i * 7 + k] = n[k + 1];
    arr[i * 7 + 6] = v;
  });
  low = min.v;
  high = max.v;
  gl.bindBuffer(gl.ARRAY_BUFFER, buffers[0]);
  gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
  for (let i = 0; i < 3; i++) {
    gl.enableVertexAttribArray(i);
    gl.vertexAttribPointer(i, i === 2 ? 1 : 3, gl.FLOAT, false, 28, i * 12);
  }
}
function basis() {
  const c = Math.cos(az),
    s = Math.sin(az),
    a = Math.cos(el),
    b = Math.sin(el);
  return [
    [c, s, 0],
    [-s * b, c * b, a],
    [s * a, -c * a, b],
  ];
}
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function project(n, k = scale) {
  const v = [0, 1, 2].map(
    (i) => (n[i + 1] + k * n[i + 4] - center[i]) / params.length,
  );
  const z = dot(cam[2], v),
    f = zoom / (1 - z * aspect);
  return [
    canvas.clientWidth / 2 + panX + f * dot(cam[0], v),
    canvas.clientHeight / 2 + panY - f * dot(cam[1], v),
    z,
  ];
}
function fit(view) {
  if (!mesh) return;
  if (view) [az, el] = view;
  center = plate
    ? [full ? 0 : params.length / 4, full ? 0 : params.width / 4, 0]
    : [
        params.length / 2,
        params.width / 2,
        params.height / 2 +
          (Number($("factor").value) * current.tip_mean_mm) / 2,
      ];
  cam = basis();
  aspect = $("persp").checked ? 0.68 : 0;
  zoom = 1;
  panX = panY = 0;
  let x0 = Infinity,
    x1 = -Infinity,
    y0 = Infinity,
    y1 = -Infinity;
  for (const n of data.nodes) {
    for (const m of full
      ? [n, reflect(n, -1, -1), reflect(n, -1, 1), reflect(n, 1, -1)]
      : [n]) {
      for (const k of [0, mode === 0 ? 0 : +$("factor").value]) {
        const [x, y] = project(m, k);
        x0 = Math.min(x, x0);
        x1 = Math.max(x, x1);
        y0 = Math.min(y, y0);
        y1 = Math.max(y, y1);
      }
    }
  }
  zoom = Math.min(
    (canvas.clientWidth * 0.76) / (x1 - x0 || 1e-6),
    (canvas.clientHeight * 0.64) / (y1 - y0 || 1e-6),
  );
  panX = ((canvas.clientWidth - x0 - x1) * zoom) / 2;
  panY = ((canvas.clientHeight - y0 - y1) * zoom) / 2;
  draw();
}
function draw(ratio = window.devicePixelRatio, transparent = false) {
  if (!mesh) return;
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  if (!w || !h) return;
  if (
    canvas.width !== Math.round(w * ratio) ||
    canvas.height !== Math.round(h * ratio)
  ) {
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
  }
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LEQUAL);
  gl.enable(gl.BLEND);
  gl.blendFuncSeparate(
    gl.SRC_ALPHA,
    gl.ONE_MINUS_SRC_ALPHA,
    gl.ONE,
    gl.ONE_MINUS_SRC_ALPHA,
  );
  cam = basis();
  aspect = $("persp").checked ? 0.68 : 0;
  scale = mode === 0 ? 0 : +$("factor").value * phase;
  colors = palettes[$("palette").selectedIndex];
  gl.uniformMatrix3fv(
    loc("view"),
    false,
    [0, 1, 2].flatMap((i) => cam.map((r) => r[i] / params.length)),
  );
  gl.uniform3fv(loc("center"), center);
  gl.uniform1f(loc("perspective"), aspect);
  gl.uniform2f(loc("size"), w, h);
  gl.uniform2f(loc("pan"), panX, -panY);
  gl.uniform1f(loc("zoom"), zoom);
  gl.uniform2f(loc("range"), low, high);
  gl.uniform3fv(
    loc("colors[0]"),
    colors.flatMap((c) => c.match(/../g).map((s) => parseInt(s, 16) / 255)),
  );
  function pass(i, k, ink) {
    gl.uniform1f(loc("scale"), k);
    gl.uniform4fv(loc("ink"), ink);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers[i]);
    gl.drawElements(
      i === 1 ? gl.TRIANGLES : gl.LINES,
      i === 1 ? mesh.tri.length : mesh.lines.length,
      gl.UNSIGNED_INT,
      0,
    );
  }
  const light = document.body.classList.contains("light") || transparent;
  if (mode === 2)
    pass(2, 0, light ? [0.27, 0.38, 0.5, 0.18] : [0.6, 0.75, 0.88, 0.21]);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(1, 1);
  if (mode !== 3) pass(1, scale, [0, 0, 0, 0]);
  gl.disable(gl.POLYGON_OFFSET_FILL);
  if (mode === 3 || $("wire").checked)
    pass(
      2,
      scale,
      mode === 3 && !light
        ? [0.44, 0.81, 0.94, 0.8]
        : [0.02, 0.07, 0.14, mode === 3 ? 0.75 : plate ? 0.36 : 0.17],
    );
  overlay(w, h, ratio, light);
}
function pick(x, y) {
  if (!mesh) return;
  const ps = [],
    p = (i) => (ps[i] ??= project(mesh.points[i]));
  let best = -Infinity,
    result;
  for (let i = 0; i < mesh.tri.length; i += 3) {
    const a = p(mesh.tri[i]),
      b = p(mesh.tri[i + 1]),
      c = p(mesh.tri[i + 2]);
    const u = b[0] - a[0],
      v = b[1] - a[1],
      s = c[0] - a[0],
      t = c[1] - a[1],
      det = u * t - v * s;
    if (!det) continue;
    const l = ((x - a[0]) * t - (y - a[1]) * s) / det,
      m = ((y - a[1]) * u - (x - a[0]) * v) / det;
    if (l < 0 || m < 0 || l + m > 1) continue;
    const depth = (v) => v[2] / (1 - aspect * v[2]);
    const z = depth(a) * (1 - l - m) + depth(b) * l + depth(c) * m;
    if (z > best) {
      best = z;
      result = mesh.faces[mesh.owner[i / 3]];
    }
  }
  if (result) {
    const dist = (i) => Math.hypot(p(i)[0] - x, p(i)[1] - y);
    selectNode(
      mesh.points[result.ids.slice().sort((a, b) => dist(a) - dist(b))[0]],
      result,
    );
  }
}
let drag;
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId);
  drag = [e.clientX, e.clientY, az, el, panX, panY, e.button || e.shiftKey];
};
canvas.onpointermove = (e) => {
  if (!drag) return;
  const dx = e.clientX - drag[0],
    dy = e.clientY - drag[1];
  if (drag[6]) {
    panX = drag[4] + dx;
    panY = drag[5] + dy;
  } else {
    az = drag[2] - dx * 0.008;
    el = drag[3] + dy * 0.008;
  }
  draw();
};
canvas.onpointerup = (e) => {
  if (drag && Math.hypot(e.clientX - drag[0], e.clientY - drag[1]) < 4)
    pick(e.offsetX, e.offsetY);
  drag = null;
};
canvas.onpointercancel = () => (drag = null);
canvas.oncontextmenu = (e) => e.preventDefault();
canvas.onwheel = (e) => {
  e.preventDefault();
  const f = Math.exp(-Math.sign(e.deltaY) * 0.16);
  if (zoom * f < 5 || zoom * f > 5e6) return;
  zoom *= f;
  panX = panX * f + (e.offsetX - canvas.clientWidth / 2) * (1 - f);
  panY = panY * f + (e.offsetY - canvas.clientHeight / 2) * (1 - f);
  draw();
};
canvas.onwebglcontextlost = (e) => e.preventDefault();
canvas.onwebglcontextrestored = () => location.reload();
window.addEventListener("pagehide", (e) => {
  if (!e.persisted) {
    buffers.forEach((b) => gl.deleteBuffer(b));
    gl.deleteProgram(prog);
  }
});

function mises(n) {
  const [a, b, c, d, e, f] = n.slice(7);
  return Math.sqrt(
    ((a - b) ** 2 + (b - c) ** 2 + (a - c) ** 2) / 2 +
      3 * (d * d + e * e + f * f),
  );
}
