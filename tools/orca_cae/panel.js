// Binding to the public renderer. The only inputs are the embedded studies.
let zh = false, data, current, params, ips, report, index, check, selected;
let version = 0, phase = 1, timer, running = false;
const tr = (en, cn) => zh ? cn : en;
const fmt = x => Number(x.toPrecision(6)).toString();
const pct = x => x == null ? '—' : (100 * x).toFixed(4) + '%';
const rel = (a, b) => Math.abs((a - b) / b);
const metric = r => plate ? r.ccx.kt_gross : r.tip_mean_mm;
const step = i => plate ? rows[i].arc : i + 1;
const change = i => i > 0 ? rel(metric(rows[i-1]), metric(rows[i])) : null;
const keyFor = i => (plate ? 'plate' : 'beam') + i;
const fields = ['|U|', 'U1', 'U2', 'U3', 'S11', 'S22', 'S33', 'S12', 'S13', 'S23', 'von Mises'];

async function unpack(key) {
  const bytes = Uint8Array.from(atob($(key).textContent), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).json();
}
function match(actual, expected) {
  if (!Number.isFinite(actual) || !Number.isFinite(expected) ||
      Math.abs(actual - expected) > 1e-9 * Math.max(1, Math.abs(expected))) {
    throw Error('Field / catalog mismatch');
  }
}
// Same physical location on every mesh, irrespective of the display settings.
// CPS6 corner recovery uses 3 in-plane points and 3 layers per point.
function verify(d, table, row) {
  const p = params;
  match(d.nodes.length, row.nodes);
  match((plate ? d.faces : d.cells).length, row.elements);
  let value, ref, delta, force, balance, limit, fixed = 0, stress, independent, valid;
  const tol = report.tolerance ?? report.change_tolerance;
  if (plate) {
    match(table.length, row.elements);
    const q = p.diameter / p.width;
    ref = (3 - 3.14*q + 3.667*q*q - 1.527*q**3) / (1 - q);
    const node = new Map(d.nodes.map(n => [n[0], n]));
    const top = node.get(d.crown);
    match(top[1], 0);
    match(top[2], p.diameter / 2);
    const estimates = [];
    for (const [fi, f] of d.faces.entries()) {
      const j = f.slice(1, 4).indexOf(d.crown);
      if (j < 0) continue;
      const ip = table[fi];
      const a = [0, 1, 2].map(k => (5*ip[k][0] + 8*ip[k+3][0] + 5*ip[k+6][0]) / 18);
      estimates.push(2*a[j] - (a[0] + a[1] + a[2]) / 3);
      // Independent strain from the quadratic edge adjoining the crown.
      for (const next of [(j+1)%3, (j+2)%3]) {
        const other = node.get(f[next+1]);
        const mid = node.get(f[4 + (next === (j+1)%3 ? j : next)]);
        const onRim = n => Math.abs(Math.hypot(n[1], n[2]) - p.diameter/2) < 1e-6;
        if (!onRim(other) || !onRim(mid)) continue;
        const slope = k => -3*top[k] + 4*mid[k] - other[k];
        independent = p.young * slope(4) / slope(1);
      }
    }
    stress = estimates.reduce((a,b) => a+b, 0) / estimates.length;
    match(stress, top[7]);
    match(stress, row.ccx.crown_s11_MPa);
    match(independent, row.ccx.edge_strain_MPa);
    value = stress / p.traction;
    for (const n of d.nodes) for (const j of [1, 2])
      if (Math.abs(n[j]) < 1e-7) fixed = Math.max(fixed, Math.abs(n[j+3]));
    force = row.ccx.reaction_x_N;
    balance = rel(force, -p.width * p.thickness * p.traction / 2);
    limit = .015;
    valid = fixed < 1e-8 && balance < .001 && row.min_det > 0 && rel(stress, independent) <= .005;
  } else {
    const end = d.nodes.filter(n => n[1] === p.length);
    match(end.length, (row.mesh[1]+1) * (row.mesh[2]+1));
    value = end.reduce((s,n) => s+n[6], 0) / end.length;
    for (const n of d.nodes) if (n[1] === 0)
      fixed = Math.max(fixed, Math.abs(n[4]), Math.abs(n[5]), Math.abs(n[6]));
    ref = -4*p.load*p.length**3 / (p.young*p.width*p.height**3);
    force = row.root_rf3_N;
    balance = rel(force, p.load);
    limit = .01;
    valid = value < 0 && fixed < 1e-9 && balance <= .001 && row.warnings === 0;
  }
  match(value, metric(row));
  match(balance, plate ? row.ccx.force_error : row.balance_error);
  match(fixed, plate ? row.ccx.symmetry_mm : row.root_u_max_mm);
  delta = rel(value, ref);
  match(delta, plate ? row.ccx.finite_error : row.theory_error);
  const converged = index >= 2 && change(index) <= tol && change(index-1) <= tol;
  return { value, ref, force, delta, balance, fixed, stress, independent, tol, limit,
           converged, ok: valid && converged && delta <= limit };
}

function stop() {
  cancelAnimationFrame(timer);
  running = false;
  phase = 1;
  $('playIcon').setAttribute('d','M7 4 20 12 7 20Z');
  $('play').setAttribute('aria-pressed','false');
}
function startStudy(isPlate) {
  plate = isPlate;
  report = isPlate ? cases.plate : cases.beam;
  params = report.plate || report.initial;
  rows = report.levels;
  full = isPlate;
  $('full').hidden = $('rim').hidden = !plate;
  $('full').setAttribute('aria-pressed',String(full));
  $('beamBtn').setAttribute('aria-pressed', String(!plate));
  $('plateBtn').setAttribute('aria-pressed', String(plate));
  $('wire').checked = false;
  $('factor').max = plate ? 1200 : 250;
  $('factor').value = plate ? 0 : 110;
  mode = plate ? 1 : 2;
  field = plate ? 4 : 0;
  labels();
  go(rows.length-1, true);
}
async function go(i, reset = false) {
  const ticket = ++version;
  const key = keyFor(i);
  const refit = reset || !mesh;
  stop();
  index = i;
  mesh = data = current = check = ips = selected = drag = null;
  delete document.body.dataset.ready;
  $('probe').replaceChildren();
  $('stage').querySelectorAll('canvas').forEach(el => el.style.visibility = 'hidden');
  $('scaleLabel').textContent = '—';
  $('busy').textContent = tr('Reading fields…','读取场数据…');
  $('chart').replaceChildren();
  document.querySelector('.view').inert = true;
  displaySteps();
  try {
    const [obj, table] = await Promise.all([unpack(key), plate ? unpack(key+'ip') : null]);
    if (ticket !== version) return;
    current = rows[i];
    check = verify(obj, table, current);
    data = obj;
    ips = table;
    geometry(data);
    $('stage').querySelectorAll('canvas').forEach(el => el.style.visibility = '');
    if (refit) fit(plate ? [0, Math.PI/2] : [.57, .58]);
    else draw();
    refresh();
    $('busy').textContent = '';
    document.querySelector('.view').inert = false;
    document.body.dataset.ready = key;
  } catch (e) {
    if (ticket !== version) return;
    mesh = check = null;
    $('busy').textContent = tr('Fields unavailable or inconsistent.','数据缺失或不一致，无法复核。');
    console.error(e);
  }
}
function labels() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  document.querySelectorAll('[data-t]').forEach(el => el.textContent = tr(...el.dataset.t.split('|')));
  $('lang').textContent = tr('中文','EN');
  $('field').replaceChildren(...fields.slice(0,plate ? 11 : 4).map((f,j) =>
    new Option(f + (j < 4 ? ' · mm' : ' · MPa'), j)));
  $('field').selectedIndex = field;
  ['Spectrum','Viridis','Balance'].forEach((s,j) => $('palette').options[j].text = tr(s,['光谱','翠绿','冷暖'][j]));
  for (const [id, msg] of Object.entries({
    field: tr('Field','场变量'), fit: tr('Reset view','复位视角'),
    scene: tr('3D model. Arrow keys orbit, + and − zoom, Home fits.','三维模型。方向键旋转，加减缩放，Home 复位。'),
    palette: tr('Palette','色谱'), play: tr('Animate static displacement','播放静力位移缩放演示')
  })) {
    $(id).title = msg;
    $(id).setAttribute('aria-label', msg);
  }
  $('load').textContent = plate ? tr('Tension · ','拉伸 · ')+params.traction+' MPa' :
                                    tr('End load · ','端部载荷 · ')+params.load+' N';
  $('solver').textContent = 'CalculiX · ' + (plate ? 'CPS6' : 'C3D8I');
  $('target').textContent = plate ? tr('Probe crown','查询孔顶') : tr('Probe tip','查询梁端');
  $('method').textContent = plate ?
    tr('300 × 100 × 1 mm · Ø20 mm. Mirror reconstructs the quarter model. Counts refer to the solved quarter. S11 at the crown is extrapolated from integration points (5:8:5 through thickness) and averaged at the node. The independent edge check uses displacement. Gross Kt uses 10 MPa traction. The reference corrects for finite width. Kirsch gives 3 for an infinite plate.',
       '300 × 100 × 1 mm · 孔径 20 mm。镜像重建四分之一模型，统计量仅含求解区域。孔顶 S11 按厚度 5:8:5 加权，由积分点外推并做节点平均，另用孔缘位移独立复核。毛截面 Kt 以 10 MPa 为分母。参考值含有限板宽修正，无限板 Kirsch 解为 3。') :
    tr('1,000 × 10 × 10 mm · E = 210 GPa. Fixed at x = 0, loaded in −Z. Tip displacement is the mean of U3 over the entire free face. Euler–Bernoulli reference: −FL³/(3EI).',
       '1,000 × 10 × 10 mm · E = 210 GPa。x = 0 固定，沿 −Z 加载。挠度取整个自由端面 U3 均值。欧拉梁参考值为 −FL³/(3EI)。');
  $('method').textContent += tr(' Playback only scales static displacement. Fields and probes stay unscaled. Reaction forces come from the published report.',' 动画仅缩放静力位移，色标及测点读数未放大。反力来自公开报告。');
}
function displaySteps() {
  $('levelText').textContent = plate ? step(index)+tr(' / quarter arc',' 段 / 四分之一孔弧') : rows[index].mesh.join(' × ');
  const active = $('steps').contains(document.activeElement);
  $('steps').replaceChildren(...rows.map((r,i) => {
    const b = document.createElement('button');
    b.setAttribute('aria-pressed',String(index === i));
    b.textContent = plate ? step(i) : 'L'+step(i);
    b.title = r.elements+tr(' elements',' 单元')+' · '+metric(r).toFixed(6);
    b.onclick = () => go(i);
    return b;
  }));
  if (active) $('steps').children[index].focus({ preventScroll: true });
}
function refresh() {
  displaySteps();
  const c = check, r = current, p = params;
  $('nodeCount').textContent = (plate ? tr('¼ mesh · ','¼ 模型 · ') : '')+r.nodes.toLocaleString('en-US')+tr(' nodes',' 节点');
  $('elementCount').textContent = r.elements.toLocaleString('en-US')+tr(' elements',' 单元');
  $('metricLabel').textContent = plate ? tr('Gross Kₜ · crown','孔顶毛截面 Kₜ') : tr('Mean tip U₃','梁端平均 U₃');
  $('metric').textContent = c.value.toFixed(6)+(plate ? '' : ' mm');
  $('verdict').classList.toggle('ok', c.ok);
  $('verdict').textContent = c.ok ? tr('✓ Checks passed','✓ 复核通过') :
    c.converged ? tr('Check limits','复核未通过') : tr('Not converged','尚未收敛');
  $('reference').textContent = (plate ? tr('Finite width ','有限宽 ') : tr('Theory ','理论 '))+c.ref.toFixed(5);
  $('error').textContent = tr('Error ','偏差 ')+pct(c.delta);
  const items = [
    [tr('Last two changes','最近两次变化'),pct(change(index-1))+' / '+pct(change(index))],
    ...(plate ? [
      [tr('Crown S11','孔顶 S11'),fmt(c.stress)+' MPa'],
      [tr('Edge strain × E','孔缘应变 × E'),fmt(c.independent)+' MPa'],
    ] : [[tr('Fixed end · max |Uᵢ|','固定端最大 |Uᵢ|'),fmt(c.fixed)+' mm']]),
    [tr('Reaction · report','反力 · 报告'),fmt(c.force)+' N'],
    [tr('Balance error','平衡误差'),pct(c.balance)]
  ];
  $('audit').replaceChildren(...items.flatMap(([label,value]) => {
    const dt = document.createElement('dt'), dd = document.createElement('dd');
    dt.textContent = label;
    dd.textContent = value;
    return [dt, dd];
  }));
  $('rule').textContent = tr('Two consecutive changes ≤ ','连续两次变化 ≤ ')+(c.tol*100)+'%'+
    tr(' and reference error ≤ ','，参考偏差 ≤ ')+(c.limit*100)+'%'+
    (plate ? tr('. Edge discrepancy ≤ 0.5%.','，孔缘核对偏差 ≤ 0.5%。') : tr('.','。'));
  chart();
  probeText();
  legend();
}
function chart() {
  const values = rows.map(metric);
  const ref = check.ref;
  const floor = Math.min(...values,ref), ceil = Math.max(...values,ref);
  const X = i => 14 + 292*i/(rows.length-1);
  const Y = v => 12 + 66*(ceil-v)/(ceil-floor);
  const coords = values.map((v,i) => X(i)+','+Y(v)).join(' ');
  const ns = 'http://www.w3.org/2000/svg';
  function shape(tag,attrs,parent) {
    const el = document.createElementNS(ns,tag);
    for (const [name,value] of Object.entries(attrs)) el.setAttribute(name,value);
    parent.append(el);
    return el;
  }
  const target = $('chart');
  target.replaceChildren();
  const svg = shape('svg',{viewBox:'0 0 320 105',stroke:'none'},target);
  shape('path',{d:'M0 44H320 M0 78H320',stroke:'var(--edge)','stroke-width':1},svg);
  shape('path',{d:'M0 '+Y(ref)+'H320',stroke:'var(--hot)','stroke-width':1.2,'stroke-dasharray':'4 4'},svg);
  shape('polyline',{points:coords,stroke:'var(--accent)','stroke-width':2},svg);
  values.forEach((v,i) => {
    const x = X(i), y = Y(v), here = index === i;
    const g = shape('g',{class:'point'},svg);
    shape('title',{},g).textContent = rows[i].elements+tr(' elements',' 单元')+' · '+v.toFixed(6)+(plate?'':' mm');
    shape('rect',{x:x-15,y:0,width:30,height:104,fill:'transparent'},g);
    shape('circle',{class:'dot',cx:x,cy:y,r:here ? 5.5 : 3.6,fill:here?'var(--accent)':'var(--bg)',stroke:'var(--accent)','stroke-width':2},g);
    shape('text',{x,y:100,'text-anchor':'middle','font-size':11,stroke:'none',fill:here?'var(--accent)':'var(--dim)'},g)
      .textContent = plate ? step(i) : 'L'+step(i);
    g.onclick = () => go(i);
  });
}
function legend() {
  $('lo').textContent = fmt(low);
  $('hi').textContent = fmt(high)+(field < 4 ? ' mm' : ' MPa');
  $('ramp').style.background = 'linear-gradient(90deg,'+
    (low === high ? [colors[0],colors[0]] : colors).map(c => '#'+c).join(',')+')';
}
function overlay(w,h,d,light) {
  const el = $('overlay');
  if (el.width !== canvas.width || el.height !== canvas.height) {
    el.width = canvas.width;
    el.height = canvas.height;
  }
  const g = el.getContext('2d');
  g.setTransform(d,0,0,d,0,0);
  g.clearRect(0,0,w,h);
  g.font = 'bold 10px monospace';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineWidth = 1.6;
  function segment(x,y,x1,y1,c) {
    g.beginPath();
    g.strokeStyle = c;
    g.moveTo(x,y);
    g.lineTo(x1,y1);
    g.stroke();
  }
  if (plate && zoom > w * 1.1) {
    g.fillStyle = getComputedStyle(document.body).backgroundColor;
    g.globalAlpha = .93;
    g.beginPath();
    g.roundRect(4,h-60,56,56,8);
    g.fill();
    g.globalAlpha = 1;
  }
  const a = light ? ['#b5362d','#11734f','#2560af'] : ['#ff9984','#59de9e','#77beff'];
  for (let j = 0; j < 3; j++) {
    const x = cam[0][j], y = -cam[1][j];
    if (Math.hypot(x,y) < .22) continue;
    segment(32,h-32,32+16*x,h-32+16*y,a[j]);
    g.fillStyle = a[j];
    g.fillText('XYZ'[j],32+23*x,h-32+23*y);
  }
  if (selected) {
    const [x,y] = project(selected.n);
    g.beginPath();
    g.arc(x,y,5,0,Math.PI*2);
    g.strokeStyle = '#102030';
    g.lineWidth = 4;
    g.stroke();
    g.lineWidth = 2;
    g.strokeStyle = '#fff';
    g.stroke();
  }
  $('scaleLabel').textContent = Math.round(scale)+'×';
}
function selectNode(n,f) {
  selected = {n,f};
  probeText();
  draw();
}
function probeText() {
  const el = $('probe');
  el.replaceChildren();
  if (!selected) {
    el.textContent = tr('Drag to rotate · Scroll to zoom · Click to probe','拖动旋转 · 滚轮缩放 · 点击查询');
    return;
  }
  const {n, f} = selected;
  const close = document.createElement('button');
  close.textContent = '×';
  close.setAttribute('aria-label',tr('Clear probe','清除测点'));
  close.onclick = () => { selected = null; probeText(); draw(); };
  el.append(close);
  function line(tag, message) {
    const part = document.createElement(tag);
    part.textContent = message;
    el.append(part);
  }
  const reflected = f.x < 0 || f.y < 0;
  line('strong', (reflected ? tr('Mirror · ','镜像 · ') : '')+'N'+n[0]+' · E'+f.id+'  ');
  line('b', fields[field]+' = '+fmt(scalar(n))+(field<4 ? ' mm' : ' MPa'));
  line('p','XYZ (mm)  '+n.slice(1,4).map(fmt).join(', ')+'  ·  U (mm)  '+n.slice(4,7).map(fmt).join(', '));
  if (plate) {
    const list = ips[f.fi].map(v => reflect([0,0,0,0,0,0,0,...v],f.x,f.y));
    const component = field < 4 ? 4 : field;
    const values = list.map(m => component === 10 ? mises(m) : m[component+3]);
    line('p',tr('Extrapolated nodal average','外推节点平均')+' · S11 '+fmt(n[7])+' MPa');
    line('p',tr('Element IP range','单元积分点范围')+' · '+fields[component]+' '+
      fmt(Math.min(...values))+' … '+fmt(Math.max(...values))+' MPa');
  }
}
$('rim').onclick = () => {
  stop();
  fit([0, Math.PI/2]);
  zoom = Math.min(canvas.clientWidth,canvas.clientHeight) * params.length / (3.6*params.diameter);
  const offset = full ? 0 : params.diameter * .65;
  panX = (center[0]-offset)*zoom/params.length;
  panY = (offset-center[1])*zoom/params.length;
  draw();
};
$('target').onclick = () => {
  const node = plate ? data.nodes.find(n => n[0] === data.crown) :
    data.nodes.find(n => n[1] === params.length && n[2] === 0 && n[3] === params.height);
  const face = mesh.faces.find(f => f.ids.some(i => mesh.points[i] === node));
  selectNode(node,face);
};
$('lang').onclick = () => {
  zh = !zh;
  labels();
  if (check) refresh();
  else displaySteps();
};
$('beamBtn').onclick = () => startStudy(false);
$('plateBtn').onclick = () => startStudy(true);
$('fit').onclick = () => fit(plate ? [0, Math.PI/2] : [.57,.58]);
$('full').onclick = () => {
  full = !full;
  $('full').setAttribute('aria-pressed',String(full));
  selected = null;
  probeText();
  geometry(data);
  fit();
  legend();
};
$('wire').onchange = () => draw();
$('field').onchange = () => {
  field = $('field').selectedIndex;
  colorize();
  draw();
  legend();
  probeText();
};
$('palette').onchange = () => { draw(); legend(); };
$('factor').oninput = () => { stop(); fit(); };
$('play').onclick = () => {
  if (running) { stop(); draw(); return; }
  if (+$('factor').value === 0) {
    $('factor').value = plate ? 800 : 110;
    fit();
  }
  running = true;
  $('play').setAttribute('aria-pressed','true');
  $('playIcon').setAttribute('d','M5 4H10V20H5Z M14 4H19V20H14Z');
  const t0 = performance.now();
  function tick(t) {
    if (!running) return;
    phase = (1+Math.cos((t-t0)*Math.PI/1350))/2;
    draw();
    timer = requestAnimationFrame(tick);
  }
  timer = requestAnimationFrame(tick);
};
canvas.onkeydown = e => {
  if (!mesh) return;
  switch (e.key) {
    case 'ArrowLeft': az += .12; break;
    case 'ArrowRight': az -= .12; break;
    case 'ArrowUp': el += .12; break;
    case 'ArrowDown': el -= .12; break;
    case '+': case '=': zoom *= 1.15; break;
    case '-': zoom /= 1.15; break;
    case 'Home': $('fit').click(); break;
    default: return;
  }
  e.preventDefault();
  draw();
};
function theme(scheme) {
  if (['dark','light'].includes(scheme)) document.documentElement.style.colorScheme = scheme;
  const rgb = getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g).map(Number);
  const light = scheme ? scheme === 'light' : (rgb[0]*.21 + rgb[1]*.72 + rgb[2]*.07 > 140);
  document.body.classList.toggle('light',light);
  if (mesh) draw();
}
theme(document.documentElement.classList.contains('dark') ? 'dark' :
      document.documentElement.classList.contains('light') ? 'light' : undefined);
window.orca?.on?.('theme', ({colorScheme}) => theme(colorScheme));
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => theme());
// Preserve the user's focus when a probe or translated label resizes the panel.
let previousSize;
new ResizeObserver(() => {
  const size = [canvas.clientWidth, canvas.clientHeight];
  if (!size[0] || !size[1]) return;
  if (mesh && previousSize) {
    const ratio = Math.min(...size.map((v,i) => v / previousSize[i]));
    if (size[0] !== previousSize[0]) fit();
    else {
      zoom *= ratio;
      panX *= ratio;
      panY *= ratio;
      draw();
    }
  }
  previousSize = size;
}).observe(canvas);
window.addEventListener('pagehide',stop);
startStudy(false);
