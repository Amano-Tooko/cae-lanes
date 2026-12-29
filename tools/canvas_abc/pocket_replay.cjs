// Recreate the public offset-hole benchmark. No imports from local study folders.
const fs = require('node:fs')
const path = require('node:path')
const F = require('./free/core.js')
const wasm = fs.readFileSync(path.join(__dirname,'../../build/abc/fem/band.wasm'))
F.run(wasm,F.example('offset')).then(({results,review})=>{
  if (!review.checks || review.mesh || results.length!==4) throw Error('Review the public diagnostic caption')
  process.stdout.write(JSON.stringify(results.map(r=>({
    level:r.level, points:r.X, triangles:r.tri, mises:r.stress.map(row=>row[3])
  }))))
})
