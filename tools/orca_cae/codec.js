// Inverse of tools/orca_cae/build.py. Only inflate the selected mesh and IP table.
async function loadPackets(key) {
  const names = key.startsWith('plate') ? [key, key+'ip'] : [key];
  return Promise.all(names.map(async name => {
    const bytes = Uint8Array.from(atob($(name).textContent), c => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }));
}

function reader(bytes) {
  let offset = 0;
  function column(length, width = 4) {
    // For binary64, first read the low four planes, then the high four.
    if (offset + length * width > bytes.length) throw Error('Truncated field');
    const words = new Uint32Array(length);
    for (let j = 0; j < width; j++) {
      for (let i = 0; i < length; i++) words[i] |= bytes[offset++] << (8*j);
    }
    return words;
  }
  return {
    column,
    finish() { if (offset !== bytes.length) throw Error('Unexpected field size'); }
  };
}

function ccxNumber(word) {
  // Decimal parsing gives the same binary64 value as the original JSON.
  // Multiplying by a floating-point power of ten could round twice.
  const exponent = ((word >>> 24) & 127) - 64 - 6;
  const value = Number((word & 0xffffff) + 'e' + exponent);
  return word >>> 31 ? -value : value;
}

function addDisplacements(input, nodes) {
  for (let j = 4; j <= 6; j++) {
    const words = input.column(nodes.length);
    for (let i = 0; i < nodes.length; i++) nodes[i][j] = ccxNumber(words[i]);
  }
  input.finish();
}

function beamMesh(input, p, row) {
  const [nx, ny, nz] = row.mesh;
  const nodes = [], cells = [], faces = [];
  const dx = (ny+1)*(nz+1), dy = nz+1;
  for (let i=0; i<=nx; i++) for (let j=0; j<=ny; j++) for (let k=0; k<=nz; k++) {
    const a = nodes.length+1;
    nodes.push([a, i*p.length/nx, j*p.width/ny, k*p.height/nz]);
    if (i === nx || j === ny || k === nz) continue;
    const b = a+dx, c = b+dy, d = a+dy;
    const id = cells.push([a,b,c,d,a+1,b+1,c+1,d+1]);
    // Original CCX element order and viewer_demo exterior face order.
    if (k === 0)    faces.push([id,a,b,c,d]);
    if (k === nz-1) faces.push([id,a+1,b+1,c+1,d+1]);
    if (j === 0)    faces.push([id,a,b,b+1,a+1]);
    if (i === nx-1) faces.push([id,b,c,c+1,b+1]);
    if (j === ny-1) faces.push([id,c,d,d+1,c+1]);
    if (i === 0)    faces.push([id,d,a,a+1,d+1]);
  }
  addDisplacements(input, nodes);
  return {nodes, faces, cells};
}

function ipTable(input, count) {
  const table = Array.from({length:count}, () => Array.from({length:9}, () => []));
  for (let j=0; j<6; j++) {
    let base;
    for (let layer=0; layer<3; layer++) {
      const words = input.column(3*count);
      if (layer === 0) base = words;
      const residual = layer === 2 || (layer === 1 && j < 4);
      for (let i=0; i<words.length; i++) {
        const word = residual ? words[i] ^ base[i] : words[i];
        table[Math.floor(i/3)][layer*3+i%3][j] = ccxNumber(word);
      }
    }
  }
  input.finish();
  return table;
}

// Match the compensated sums in the public Python export, including near-zero shears.
function mean(values) {
  let sum = 0, correction = 0;
  for (const x of values) {
    const next = sum + x;
    correction += Math.abs(sum) >= Math.abs(x) ? (sum-next)+x : (x-next)+sum;
    sum = next;
  }
  return (sum+correction) / values.length;
}

function recover(nodes, faces, table) {
  // Same 5:8:5 integration, corner extrapolation, then midside and nodal
  // averaging as cae_lanes/viewer/pack.py. Keep element order for summation.
  const atNode = nodes.map(() => []);
  for (let j=0; j<6; j++) {
    for (let fi=0; fi<faces.length; fi++) {
      const f = faces[fi], ip = table[fi];
      const plane = [0,1,2].map(k => (5*ip[k][j]+8*ip[k+3][j]+5*ip[k+6][j])/18);
      const center = mean(plane);
      const corner = plane.map(x => 2*x-center);
      for (let k=0; k<3; k++) {
        atNode[f[k+1]-1].push(corner[k]);
        atNode[f[k+4]-1].push((corner[k]+corner[(k+1)%3])/2);
      }
    }
    for (let i=0; i<nodes.length; i++) {
      nodes[i][7+j] = mean(atNode[i]);
      atNode[i].length = 0;
    }
  }
}

function plateMesh(bytes, row, table) {
  const header = new DataView(bytes.buffer, 0, 4);
  const first = header.getUint16(0, true), crown = header.getUint16(2, true);
  const input = reader(bytes.subarray(4));
  const nodes = Array.from({length:row.nodes}, (_,i) => [i+1, 0, 0, 0]);
  const faces = Array.from({length:row.elements}, (_,i) => [first+i]);
  for (let j=1; j<=6; j++) {
    const ids = input.column(faces.length, 2);
    for (let i=0; i<faces.length; i++) faces[i][j] = ids[i];
  }
  const mids = new Map();
  for (const f of faces) for (let j=0; j<3; j++)
    mids.set(f[j+4], [f[j+1]-1, f[1+(j+1)%3]-1]);
  const scratch = new DataView(new ArrayBuffer(8));
  for (let j=1; j<=2; j++) {
    const lo = input.column(nodes.length), hi = input.column(nodes.length);
    for (let i=0; i<nodes.length; i++) {
      const edge = mids.get(i+1);
      const predictor = edge ? (nodes[edge[0]][j]+nodes[edge[1]][j])/2 : 0;
      scratch.setFloat64(0, predictor, true);
      scratch.setUint32(0, scratch.getUint32(0,true) ^ lo[i], true);
      scratch.setUint32(4, scratch.getUint32(4,true) ^ hi[i], true);
      nodes[i][j] = scratch.getFloat64(0, true);
    }
  }
  addDisplacements(input, nodes);
  recover(nodes, faces, table);
  return {nodes, faces, crown};
}

function decode([meshBytes, stressBytes], params, row) {
  if (!stressBytes) return [beamMesh(reader(meshBytes), params, row), null];
  const table = ipTable(reader(stressBytes), row.elements);
  return [plateMesh(meshBytes, row, table), table];
}
