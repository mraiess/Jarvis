// Bundle the shipping renderer into one offline, synthetic-only benchmark page.
import { build } from "esbuild";
import { chromium } from "playwright";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";

const dest = resolve(process.argv[2] || "dist/Cortex-Atlas-Demo.html");
const script = await build({
  stdin: {
    resolveDir: process.cwd(),
    contents: `
import {position,scene} from "./src/atlasScene";
import {activitySince} from "./src/atlasActivity";
const canvas=document.querySelector("canvas"), by=id=>document.getElementById(id);
const groups=["Aurora","Tidal","Orchid","Lumen","Expo","Atelier","Selene","Workshop","Circuit","Drift"];
let graph,selected;
function synthetic(count){
 const nodes=Array.from({length:count},(_,i)=>({id:"n"+i,subject:"Study "+(i+1),kind:["project","fact","person","note","decision"][i%5],project:groups[i%10],updated:1}));
 const edges=nodes.slice(10).map((node,i)=>({src:"n"+i,dst:node.id,relation:"about",confirmed:1,created:2}))
 return {nodes,edges};
}
const engine=scene(canvas,{pick(n){choose(n)},hover(n){by("hover").textContent=n?n.project+"  /  "+n.subject:"Drag to orbit · Scroll to zoom · Select a ring"},fallback(){by("hover").textContent="WebGL 2 unavailable"}});
function draw(){
 engine.update({...graph,selected,hits:new Set(),paths:new Set(),links:true});
}
function choose(n){
 selected=n.id;draw();engine.focus(n.id);by("record").textContent=n.subject+" · "+n.project+" · "+n.kind;
}
function load(count){
 graph=synthetic(count);selected=undefined;draw();engine.reset();by("record").textContent=count+" records · "+graph.edges.length+" fixture links";
}
function controls(){
 engine.controls(by("pause").checked,by("orbit").checked,"Auto")
}
by("count").onchange=e=>load(+e.target.value);
by("pause").onchange=by("orbit").onchange=controls;
by("reset").onclick=()=>{by("orbit").checked=false;controls();load(+by("count").value)};
by("pulse").onclick=()=>{engine.signal({id:1,label:"synthetic",nodes:["n0","n10","n20"],paths:["n0/about/n10","n10/about/n20"]})};
by("focus").onclick=()=>choose(graph.nodes[0]);
by("plus").onclick=()=>engine.changeZoom(1.2);
by("minus").onclick=()=>engine.changeZoom(0.83);
load(100);
window.test=()=>{
 const n=graph.nodes[0],edge=graph.edges[0];
 const event={id:2,type:"mission.verified",trace:[{src:n.id,revision:1,dst:edge.dst,target_revision:1,relation:edge.relation,edge_created:2}]};
 const run=()=>activitySince([event,event],1,graph).signals;
 const stamp=position(n).toArray().join();
 let ok=run().length===1&&run()[0].paths[0]==="n0/about/n10"&&!activitySince([event],2,graph).signals.length;
 n.updated++;ok=ok&&!run().length;n.updated--;edge.confirmed=0;ok=ok&&!run().length;edge.confirmed=1;
 n.expires=1;ok=ok&&!run().length;delete n.expires;
 load(400);return ok&&stamp===position(graph.nodes[0]).toArray().join()
};
window.measure=async count=>{
 const start=performance.now();load(count);
 const buildMs=performance.now()-start;
 engine.controls(false,true,"Auto");
 const samples=[];let prev=0;
 for(let i=0;i<80;i++){
 const now=await new Promise(requestAnimationFrame);
 if(i>=32)samples.push(now-prev);prev=now;
 }
 const stats=engine.stats();engine.controls(true,false,"Auto");
 samples.sort((a,b)=>a-b);
 const mean=samples.reduce((s,t)=>s+t,0)/samples.length;
 const round=n=>Math.round(n*10)/10;
 return {...stats,buildMs:round(buildMs),fps:round(1000/mean),mean:round(mean),median:round(samples[24]),p95:round(samples[45])}
}
`,
  },
  write: false,
  bundle: true,
  minify: true,
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
});
const license = readFileSync("node_modules/three/LICENSE", "utf8");
writeFileSync(
  dest,
  `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'"><title>Cortex · Synthetic atlas</title>
<style>*{box-sizing:border-box}body{margin:0;background:#0a111a;color:#bdcbd8;font:14px system-ui;display:grid;grid-template-rows:auto 1fr auto;height:100dvh}header,footer{display:flex;gap:14px;align-items:center;flex-wrap:wrap;padding:15px 3%;background:#101923}header{border-bottom:1px solid #223543}b{font:600 12px monospace;color:#7ae9ef;letter-spacing:.12em}strong{margin-left:auto;color:#fcd28f}main{position:relative;background:#09131e;min-height:250px}canvas{position:absolute;width:100%;height:100%;touch-action:none;cursor:grab}aside{position:absolute;bottom:16px;width:100%;text-align:center;pointer-events:none}footer{justify-content:center;border-top:1px solid #223543}button,select{border:1px solid #36505f;background:#142430;color:white;padding:8px;border-radius:5px}button:hover{border-color:cyan}label{display:flex;align-items:center;gap:4px}</style>
<header><b>JARVIS　/　CORTEX　</b><span id="record"></span><strong>Synthetic demo · Offline</strong></header>
<main><canvas aria-label="Synthetic 3D brain"></canvas><aside id="hover">Drag to orbit · Scroll to zoom · Select a ring</aside></main>
<footer><select aria-label="Fixture size" id="count"><option>100</option><option>400</option><option>2500</option><option>10000</option></select><button id="pulse">Trace sample path</button><button id="focus">Focus first</button><button id="minus">−</button><button id="plus">+</button><button id="reset">Reset</button><label><input id="orbit" type="checkbox">Orbit</label><label><input id="pause" type="checkbox">Pause</label></footer>
<script>${script.outputFiles[0].text.replaceAll("</script", "<\\/script")}</script><!--${license}--></html>`,
);
console.log(dest);
if (process.argv.includes("--measure")) {
  const browser = await chromium.launch({
    executablePath:
      process.env.CHROMIUM_PATH ||
      (existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : undefined),
    args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1000, height: 760 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (r) => {
      errors.push("Unexpected network");
      return r.abort();
    });
    await page.goto(pathToFileURL(dest).href);
    assert.deepEqual(errors, []);
    assert(await page.evaluate(() => window.test()));
    console.log(
      browser.version(),
      await page.evaluate(() => {
        const c = document.querySelector("canvas"),
          gl = c.getContext("webgl2");
        return [
          c.clientWidth,
          c.clientHeight,
          gl.getParameter(
            gl.getExtension("WEBGL_debug_renderer_info")
              .UNMASKED_RENDERER_WEBGL,
          ),
        ];
      }),
    );
    for (const count of [100, 400, 2500, 10000]) {
      const result = await page.evaluate((n) => window.measure(n), count);
      assert.equal(result.nodes, count);
      assert.equal(result.calls, 3);
      console.log(JSON.stringify(result));
    }
    await page.locator("#focus").click();
    await page.locator("#pulse").click();
    await page.locator("#reset").click();
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
