"use strict";
// Clip the original COMSOL tetrahedra. Each new point retains its parent
// edge so the real and imaginary components are interpolated before |p|.
function cutVolume(model, mode, mm) {
  const xyz = model.xyz.slice(),
    blends = [],
    faces = [],
    cache = new Map();
  const size = xyz.length,
    z = mm / 1000;
  const dz = xyz.map((p) => (Math.abs(p[2] - z) < 1e-10 ? 0 : p[2] - z));
  function intersection(a, b) {
    if (!dz[a]) return a;
    if (!dz[b]) return b;
    const key = Math.min(a, b) * size + Math.max(a, b);
    if (cache.has(key)) return cache.get(key);
    const f = dz[a] / (dz[a] - dz[b]);
    const id = xyz.length;
    xyz.push(xyz[a].map((v, j) => (j === 2 ? z : v + (xyz[b][j] - v) * f)));
    blends.push([a, b, f]);
    cache.set(key, id);
    return id;
  }
  function outer(ids) {
    const [a, b, c] = ids.map((i) => xyz[i]);
    const u = b.map((v, i) => v - a[i]),
      v = c.map((x, i) => x - a[i]);
    const normal = [
      u[1] * v[2] - u[2] * v[1],
      u[2] * v[0] - u[0] * v[2],
      u[0] * v[1] - u[1] * v[0],
    ];
    const h = Math.hypot(...normal);
    if (!h) return;
    const shade =
      Math.abs(normal[2]) / h > 0.93
        ? null
        : Math.abs(normal[1]) / h > 0.85
          ? "shadow"
          : "shade";
    faces.push([ids, shade]);
  }
  if (mode !== "plane") {
    for (const face of model.skin) {
      if (mode === "full") {
        outer(face);
        continue;
      }
      const poly = [];
      for (let j = 0; j < 3; j++) {
        const a = face[j],
          b = face[(j + 1) % 3];
        if (dz[a] <= 0) poly.push(a);
        if (dz[a] * dz[b] < 0) poly.push(intersection(a, b));
      }
      if (poly.length >= 3) outer(poly);
    }
  }
  let slices = 0;
  if (mode === "cut" || mode === "plane") {
    const edges = [
      [0, 1],
      [0, 2],
      [0, 3],
      [1, 2],
      [1, 3],
      [2, 3],
    ];
    for (const tet of model.tet) {
      if (!tet.some((i) => dz[i] < 0) || !tet.some((i) => dz[i] >= 0)) continue;
      const ids = tet.filter((i) => !dz[i]);
      for (const [a, b] of edges) {
        const i = tet[a],
          j = tet[b];
        if (dz[i] * dz[j] < 0) ids.push(intersection(i, j));
      }
      if (ids.length < 3) continue;
      let x = 0,
        y = 0;
      for (const i of ids) {
        x += xyz[i][0];
        y += xyz[i][1];
      }
      x /= ids.length;
      y /= ids.length;
      const angle = (i) => Math.atan2(xyz[i][1] - y, xyz[i][0] - x);
      ids.sort((i, j) => angle(i) - angle(j));
      faces.push([ids, null]);
      slices++;
    }
  }
  const visible = [...new Set(faces.flatMap(([ids]) => ids))].sort(
    (a, b) => a - b,
  );
  return { xyz, blends, faces, visible, slices };
}

function unpackPressure(model) {
  if (model.values) return;
  const bytes = Uint8Array.from(atob(model.complex), (c) => c.charCodeAt(0));
  if (bytes.byteLength !== model.x.length * model.xyz.length * 8)
    throw Error("Missing volume data");
  if (new Uint16Array(new Uint8Array([1, 0]).buffer)[0] !== 1) {
    const dv = new DataView(bytes.buffer);
    for (let i = 0; i < bytes.length; i += 4)
      dv.setFloat32(i, dv.getFloat32(i, true), false);
  }
  model.values = new Float32Array(bytes.buffer);
  delete model.complex;
}

function volumePressure(model, part, step, id) {
  const n = model.xyz.length,
    pos = 2 * step * n,
    p = model.values;
  if (id < n) return [p[pos + 2 * id], p[pos + 2 * id + 1]];
  const [a, b, f] = part.blends[id - n];
  const i = pos + 2 * a,
    j = pos + 2 * b;
  return [p[i] + (p[j] - p[i]) * f, p[i + 1] + (p[j + 1] - p[i + 1]) * f];
}

function volumeSample(model, part, step, choice, angle) {
  const n = model.xyz.length,
    pos = 2 * step * n,
    p = model.values;
  const c = Math.cos(angle),
    s = Math.sin(angle);
  const scalar = choice ? Math.hypot : (a, b) => a * c - b * s;
  const result = new Float32Array(part.xyz.length);
  for (let i = 0; i < n; i++)
    result[i] = scalar(p[pos + 2 * i], p[pos + 2 * i + 1]);
  for (let i = n; i < result.length; i++)
    result[i] = scalar(...volumePressure(model, part, step, i));
  return result;
}
