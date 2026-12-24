// Run with node sandbox.mjs <Quest-source-directory> <python-executable>.
// Only isolated Quest test instances, no user configuration or inbox access.
import { randomUUID } from 'node:crypto';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import assert from 'node:assert/strict';

const root=path.resolve(process.argv[2]);
const py=path.resolve(process.argv[3]);
if (!fs.existsSync(py) || /["%&|!<>^\r\n]/.test(py)) throw Error('Choose a plain Python executable path');
process.env.PATH=path.dirname(py)+path.delimiter+process.env.PATH;
const {startSandbox,waitFor,ledgerOf}=await import(pathToFileURL(path.join(root,'tests/lib.mjs')));
const require=createRequire(path.join(root,'package.json'));
const {Client}=require('@modelcontextprotocol/sdk/client/index.js');
const {StdioClientTransport}=require('@modelcontextprotocol/sdk/client/stdio.js');
const socket=net.createServer();
await new Promise(resolve=>socket.listen(0,'127.0.0.1',resolve));
const port=socket.address().port;
await new Promise(resolve=>socket.close(resolve));
const sb=await startSandbox({name:'cae-'+randomUUID(),port,wsDirs:['positive','negative'],
  extraConfig:{codexReceipts:{enabled:false}}});
const client=new Client({name:'cae-sandbox',version:'1'});
const steps=['doctor','cad','mesh','solve','recheck','convergence','report'];
const actor=randomUUID();
async function call(name,args){
  const result=await client.callTool({name,arguments:args,_meta:{threadId:actor}});
  if(result.isError) throw Error(result.content[0].text.slice(0,350));
  return JSON.parse(result.content[0].text);
}
try {
  await client.connect(new StdioClientTransport({command:process.execPath,
    args:[path.join(root,'mcp-server.mjs')],env:{QUEST_HOME:sb.home,QUEST_TOKEN:sb.token,
    QUEST_URL:'http://127.0.0.1:'+port,CODEX_THREAD_ID:actor}}));
  console.log('sandbox',sb.home);
  for(const [key,ws] of Object.entries(sb.ws)){
    await call('quest_capabilities',{ws});
    const negative=key==='negative';
    fs.copyFileSync(new URL('./stage.py',import.meta.url),path.join(ws,'stage.py'));
    const markdown=['workspace: '+ws,...steps.flatMap((id,i)=>[
      '---node: '+id+'---',...(i?['after: '+steps[i-1]]:[]),
      'command: '+path.basename(py)+' stage.py '+id+(negative&&id==='solve'?' --omit-last':''),
      'cwd: '+ws,'success: "STAGE_OK_'+id+'"'])].join('\n');
    fs.writeFileSync(path.join(ws,'submitted.md'),markdown);
    await call('quest_plan',{ws,markdown,receipt:'pull',requestId:randomUUID()});
    if(!ledgerOf(sb.home,ws).some(e=>e.t==='node.dispatched'&&e.node==='doctor')){
      await call('quest_dispatch',{ws,node:'doctor',receipt:'pull',requestId:randomUUID()});
    }
    const done=await waitFor(()=>{
      const events=ledgerOf(sb.home,ws);
      return events.some(e=>negative ? e.t==='node.frozen'&&e.node==='convergence':
        e.t==='node.completed'&&e.node==='report') ||
        events.some(e=>e.t==='node.failed'&&(!negative||e.node!=='recheck'));
    },150000,500);
    const events=ledgerOf(sb.home,ws);
    const ids=t=>events.filter(e=>e.t===t).map(e=>e.node);
    const evidence={key,completed:ids('node.completed'),failed:ids('node.failed'),
      frozen:ids('node.frozen'),dispatched:ids('node.dispatched')};
    console.log(JSON.stringify(evidence));
    assert.ok(done);
    assert.deepEqual(evidence.completed,negative?steps.slice(0,4):steps);
    assert.deepEqual(evidence.dispatched,negative?steps.slice(0,5):steps);
    assert.deepEqual(evidence.failed,negative?['recheck']:[]);
    assert.equal(fs.existsSync(path.join(ws,'results/summary.json')),!negative);
  }
}finally{
  await client.close();
  sb.stop();
}
