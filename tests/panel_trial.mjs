// Execute the actual custom element against Python + SQLite, without a DOM renderer.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

class Element {
  constructor(tag) { this.tagName=tag; this.children=[]; this.isConnected=true; }
  attachShadow() { return new Element("shadow"); }
  append(...nodes) { this.children.push(...nodes); }
  add(node) { this.append(node); }
  setAttribute(k,v) { this[k]=v; }
  replaceChildren(...nodes) { this.children=nodes; }
  *tree() { yield this; for (const node of this.children) yield* node.tree(); }
  querySelector(tag) { return [...this.tree()].find(node=>tag.startsWith(".")?node.className===tag.slice(1):node.tagName===tag); }
}
globalThis.HTMLElement=Element;
globalThis.document={createElement: tag=>new Element(tag)};
globalThis.Option=class extends Element {
  constructor(label,value) { super("option"); this.textContent=label; this.value=value; }
};
let Component;
globalThis.customElements={get:()=>null,define:(name,ctor)=>{Component=ctor;}};
globalThis.confirm=()=>true;
await import("../prototype/bryggedagsassistent/panel.js");

async function trial(paused) {
  const child=spawn(process.env.TRIAL_PYTHON || "python3",["-B",fileURLToPath(new URL("panel_backend.py",import.meta.url))],
    {stdio:["pipe","pipe","inherit"]});
  const completion=new Promise(resolve=>child.on("close",resolve));
  const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
  const panel=new Component();
  let stream;
  async function rpc(op,data=null) {
    child.stdin.write(JSON.stringify([op,data])+"\n");
    const result=await lines.next();
    if(result.done) throw Error("Backend stopped");
    return JSON.parse(result.value);
  }
  const refresh=async (ms=0)=>stream(await rpc("advance",ms));
  panel._hass={
    callWS: async ({type,payload})=>{
      const op=type.split("/").pop();
      const result=await rpc(op,payload);
      if (stream && ["command","publish","start","inspect"].includes(op)) await refresh();
      return result;
    },
    fetchWithAuth: async (url,options)=>{
      assert.equal(url,"/api/bryggedagsassistent/v1/import");
      assert.equal(options.method,"POST");
      const result=await rpc("import");
      return {ok:!result.code,json:async()=>result};
    },
    connection:{subscribeMessage:async handler=>{
      stream=handler;
      stream(await rpc("subscribe"));
      return ()=>{stream=null;};
    }}
  };
  const nodes=()=>[...panel.root.tree()];
  const find=title=>nodes().find(n=>n.tagName==="button" && n.textContent===title);
  async function click(title) {
    const node=find(title);
    assert(node && !node.disabled,title+" unavailable: "+panel.statusText);
    await node.onclick();
  }
  try {
    await panel.connect();
    const input=panel.root.querySelector("input");
    input.files=[{name:"IPL.json",size:100}];
    await input.onchange();
    await click("Lagre import");
    await click("Rediger varighet");
    const number=panel.root.querySelector("input");
    number.valueAsNumber=42;
    number.oninput();
    await click("Start brygging");
    await click("Avbryt");
    assert.equal(panel.edited,42);
    await click("Start brygging");
    await click(paused?"Lagre og start":"Forkast og start med lagret versjon");
    assert.equal(panel.model.active.phases[0].duration_min,paused?42:150);
    await click("Neste fase");
    await refresh(77000);
    const time=()=>nodes().find(n=>n.className==="time").textContent;
    assert.equal(time(),"07:43");
    const field=panel.root.querySelector("textarea");
    field.value="Innmesk <img src=x> 65,5 °C";
    field.oninput();
    await refresh();
    assert.equal(panel.root.querySelector("textarea"),field);
    assert.equal(panel.root.querySelector("textarea").value,field.value);
    await click("Lagre kommentar");
    if (paused) {
      await click("Pause");
      assert(!find("Bekreft fasepunkt · Temperatur innmesk."));
    }
    await rpc("restart",126000);
    await panel.connect();
    assert.equal(time(),paused?"07:43":"05:37");
    assert.equal(panel.model.active.last_note.payload.note,field.value);
    if (paused) await click("Fortsett");
    await click("Bekreft fasepunkt · Temperatur innmesk.");
    assert.equal(panel.model.active.points[1].state,"confirmed");
    await click("Avslutt");
    assert.equal(panel.model.last_close.report_state,"pending");
    await click("Vis journal");
    assert(nodes().some(n=>n.textContent?.includes("Gjenopprettet")));
    assert.equal(panel.journal.filter(e=>e.kind==="state_restored").length,1);
    assert(!panel.root.querySelector("img"));
    const oldStream=stream;
    const original=panel.connect.bind(panel);
    let resync;
    panel.connect=()=>resync=original();
    stream({stream_seq:panel.seq+2});
    assert(resync);
    await resync;
    assert(panel.online);
    assert.equal(panel.seq,1);
    oldStream({stream_seq:2});
    assert.equal(panel.seq,1);
    assert.equal((await rpc("history",{session_id:panel.model.last_close.session_id})).length,panel.journal.length);
    panel.hass={user:{is_admin:false}};
    assert(!panel.online && !panel.model && !panel.journal && !panel.plans.length);
    assert(!find("Vis journal"));
    assert(!stream);
    console.log("Panel → Python → SQLite → panel:",paused?"pause 463 s":"aktiv 337 s","OK");
  } finally {
    panel.disconnectedCallback();
    child.stdin.end();
    assert.equal(await completion,0);
  }
}
await trial(false);
await trial(true);
