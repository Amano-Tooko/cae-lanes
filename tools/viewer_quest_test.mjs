// Test-only Quest source dependency. All writes use an ephemeral sandbox.
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { randomUUID } from "node:crypto";
import path from "node:path";
import net from "node:net";
import fs from "node:fs";
import assert from "node:assert/strict";
const { startSandbox } = await import(
  pathToFileURL(path.resolve(process.argv[2], "tests/lib.mjs"))
);
const socket = net.createServer();
await new Promise((r) => socket.listen(0, "127.0.0.1", r));
const port = socket.address().port;
await new Promise((r) => socket.close(r));
const sb = await startSandbox({
  name: "viewer-" + randomUUID(),
  port,
  wsDirs: ["study"],
});
try {
  for (const [kind, levels, ok] of [
    ["beam", 3, false],
    ["plate", 5, true],
  ]) {
    const dir = path.resolve(
      "build",
      "qa-" + randomUUID().replaceAll("-", "").slice(0, 20),
    );
    fs.mkdirSync(dir, { recursive: true });
    console.log(dir, sb.ws.study);
    const demo = JSON.parse(
      fs.readFileSync("viewer_demo/catalog.js", "utf8").slice(12),
    );
    const params = demo[kind].initial || demo[kind].plate;
    for (let k of ["nx", "ny", "nz"]) delete params[k];
    fs.writeFileSync(
      path.join(dir, "input.json"),
      JSON.stringify({ kind, levels, params, quest: true }),
    );
    const pr = spawn(
      process.argv[3],
      ["-m", "cae_lanes.viewer.quest_http", dir, String(port), sb.ws.study],
      { env: { ...process.env, QUEST_TOKEN: sb.token }, stdio: "inherit" },
    );
    const code = await new Promise((r) => pr.on("exit", r));
    const receipts = fs
      .readFileSync(path.join(dir, "receipts.jsonl"), "utf8")
      .trim()
      .split("\n")
      .map(JSON.parse);
    console.log(receipts.map((r) => [r.step, r.status, r.verdict, r.jobId]));
    assert.equal(code === 0, ok);
    assert.equal(fs.existsSync(path.join(dir, "report.request")), ok);
    assert.equal(fs.existsSync(path.join(dir, "result.json")), ok);
    assert.equal(fs.existsSync(path.join(dir, "diagnostic.json")), !ok);
    const { body, ws } = JSON.parse(
      fs.readFileSync(path.join(dir, "model.request")),
    );
    const again = await sb.api(
      "POST",
      "/api/run?ws=" + encodeURIComponent(ws),
      body,
    );
    assert.equal(again.json.jobId, receipts[0].jobId);
    console.log("REPLAY_OK");
  }
} finally {
  sb.stop();
}
