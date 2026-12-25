// Internal only: node quest.mjs <Quest-source-directory> <python-executable>.
// Only isolated Quest test instances, no user configuration or inbox access.
import { randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";

const root = path.resolve(process.argv[2]);
const py = path.resolve(process.argv[3]);
if (!fs.existsSync(py) || /["%&|!<>^\r\n]/.test(py))
  throw Error("Choose a plain Python executable path");
process.env.PATH = path.dirname(py) + path.delimiter + process.env.PATH;
const { startSandbox, waitFor, ledgerOf } = await import(
  pathToFileURL(path.join(root, "tests/lib.mjs"))
);
const require = createRequire(path.join(root, "package.json"));
const { Client } = require("@modelcontextprotocol/sdk/client/index.js");
const {
  StdioClientTransport,
} = require("@modelcontextprotocol/sdk/client/stdio.js");
const socket = net.createServer();
await new Promise((resolve) => socket.listen(0, "127.0.0.1", resolve));
const port = socket.address().port;
await new Promise((resolve) => socket.close(resolve));
const sb = await startSandbox({
  name: "cae-" + randomUUID(),
  port,
  wsDirs: ["study"],
  extraConfig: { codexReceipts: { enabled: false } },
});
const client = new Client({ name: "cae-sandbox", version: "1" });
const steps = [
  "model",
  "mesh",
  "solve",
  "read",
  "recheck",
  "convergence",
  "report",
];
const actor = randomUUID();
async function call(name, args) {
  const result = await client.callTool({
    name,
    arguments: args,
    _meta: { threadId: actor },
  });
  if (result.isError) throw Error(result.content[0].text.slice(0, 350));
  return JSON.parse(result.content[0].text);
}
try {
  await client.connect(
    new StdioClientTransport({
      command: process.execPath,
      args: [path.join(root, "mcp-server.mjs")],
      env: {
        QUEST_HOME: sb.home,
        QUEST_TOKEN: sb.token,
        QUEST_URL: "http://127.0.0.1:" + port,
        CODEX_THREAD_ID: actor,
      },
    }),
  );

  const ws = sb.ws.study,
    job = process.argv[4];
  await call("quest_capabilities", { ws });
  await call("quest_status", { ws });
  const script =
    "import sys,pathlib\nsys.path.insert(0," +
    JSON.stringify(process.argv[5]) +
    ")\nfrom cae_lanes.viewer.worker import run\nrun(pathlib.Path(" +
    JSON.stringify(job) +
    "),[sys.argv[1]])\n";
  fs.writeFileSync(path.join(ws, "stage.py"), script);
  const markdown = [
    "workspace: " + ws,
    ...steps.flatMap((id, i) => [
      "---node: " + id + "---",
      ...(i ? ["after: " + steps[i - 1]] : []),
      "command: " + path.basename(py) + " stage.py " + id,
      "cwd: " + ws,
      'success: "STAGE_OK_' + id + '"',
    ]),
  ].join("\n");
  const requestId = randomUUID();
  fs.writeFileSync(
    path.join(job, "quest.json"),
    JSON.stringify({ ws, requestId, markdown }),
  );
  await call("quest_plan", { ws, markdown, receipt: "pull", requestId });
  if (
    !ledgerOf(sb.home, ws).some(
      (e) => e.t === "node.dispatched" && e.node === "model",
    )
  ) {
    const dispatch = randomUUID();
    fs.writeFileSync(path.join(job, "dispatch.id"), dispatch);
    await call("quest_dispatch", {
      ws,
      node: "model",
      receipt: "pull",
      requestId: dispatch,
    });
  }
  const done = await waitFor(
    () => {
      const events = ledgerOf(sb.home, ws);
      fs.writeFileSync(path.join(job, "ledger.json"), JSON.stringify(events));
      if (events.some((e) => e.t === "node.failed" || e.t === "node.frozen")) {
        if (events.some((e) => e.t === "node.frozen" && e.node === "report"))
          throw Error("Quest delivery blocked");
        return false;
      }
      return events.some(
        (e) => e.t === "node.completed" && e.node === "report",
      );
    },
    1800000,
    500,
  );
  if (
    !done ||
    JSON.parse(fs.readFileSync(path.join(job, "result.json"))).deliverable !==
      true
  )
    throw Error("No verified report");
} finally {
  await client.close();
  sb.stop();
}
