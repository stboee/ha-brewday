// Reference observations only. Execute only with trusted, pinned upstream sources.
"use strict";
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const vm = require("node:vm");
const {createHash} = require("node:crypto");
const assert = require("node:assert/strict");
function read(file, expected) {
  const raw = readFileSync(join(process.argv[2], "package", file), "utf8").replaceAll("\r\n", "\n");
  for (const s of [raw, raw.replace(/\n$/, "")]) {
    const hash = createHash("sha1").update("blob " + Buffer.byteLength(s) + "\0").update(s).digest("hex");
    if (hash === expected) return s;
  }
  throw Error("Feil referanse: " + file);
}
const nodes = JSON.parse(read("brygging-assistent-2026.11.07-1-flow.json", "38affac7284f7288c32a6336d8563010aa64aeef"));
const template = JSON.parse(read("referansetemplate-2026-09-26-IPL-schema-1.0.json", "5c7c7eda96335e250708a9d0ece315793e30f882"));
const tests = read("test-brygging-2026.11.07-1.js", "be7ac6bdb0e0cbfd3f12c1cec8ee668ed8ef9969");
const helpers = tests.slice(tests.indexOf("const store ="), tests.indexOf("function configValue"));
const byId = new Map(nodes.map(n => [n.id, n]));
const {setupTemplate, startReference, commandPipeline, flow, runFunction} =
  vm.runInNewContext(helpers + "\n({setupTemplate,startReference,commandPipeline,flow,runFunction})",
    {vm,byId,template,Buffer,URL,console,setTimeout,clearTimeout});
setupTemplate();
const clicks = new Map();
const normalize = byId.get("bb0e083a30bb30ea").func;
for (const [ms, button, duplicate] of [[0, "Bekreft fasepunkt", false], [65, "Bekreft fasepunkt", true],
    [88, "Lagre kommentar", false], [1999, "Bekreft fasepunkt", true], [2000, "Bekreft fasepunkt", false]]) {
  const msg = vm.runInNewContext("(function(){"+normalize+"})()", {
    msg: {dashboard_button:button}, flow:clicks, Date:{now:()=>50000+ms}
  });
  assert.equal(msg.button_duplicate, duplicate);
}
console.log("Samme knapp: 65 og 1999 ms ignorert, 2000 ms godtatt. Annen knapp ved 88 ms godtatt.");
const edit = commandPipeline(runFunction("d17phasecfg00002", {phase_id:"01",property:"duration_min",payload:"42"}));
assert.equal(edit.brew.state.template_dirty, true);
assert.equal(edit.brew.state.template.phases[0].duration_min, 42);
const start = startReference(), state = start.msg.brew.state;
assert.equal(state.status, "running");
assert.equal(state.template_dirty, false);
assert.equal(state.template.phases[0].duration_min, 150);
console.log("Ulagret 42 → lagret 150");
const point = flow.get("brew_engine_lib").nextConfirmEventInfo(state);
const seconds = Math.round((point.due_ts-Date.now()) / 1000);
assert(seconds > 0);
assert(commandPipeline({command:"CONFIRM_EVENT"}).brew.state.completed_item_ids.includes("01_01"));
console.log("01_01 godkjent før forfall, sekunder igjen:", seconds);
const restored = commandPipeline({command:"RESTORE_JOURNAL", journalText:start.projection[2].payload}).brew;
assert.equal(restored.state.session_id, state.session_id);
assert.equal(restored.state.status, "running");
assert(restored.log.payload.includes("state_restored"));
console.log("Samme sesjon, running, state_restored");
for (const count of [0,4,15,16]) {
  const t = structuredClone(template);
  t.timers = t.timers.slice(0,count);
  if (count === 16) t.timers.push({...t.timers[14],id:"timer_16",order_id:16});
  const check = flow.get("template_validator").validateTemplate(t, "test-ipl.json", "LOAD_TEMPLATE");
  assert.equal(check.valid, count <= 15);
  console.log(count, "timere:", check.valid);
}

// Optional operator-facing sensor snapshots. Re-evaluate only the pinned legacy functions.
if (process.argv[3] === "--snapshots") {
  process.env.TZ = 'Europe/Oslo';
  let timestamp = 1797410000000;
  class Clock extends Date {
    static now() { return timestamp; }
    constructor(...args) { super(...(args.length ? args : [timestamp])); }
  }
  const ref = vm.runInNewContext(helpers + "\n({setupTemplate,startReference,commandPipeline,flow})",
      {vm,byId,template,Buffer,URL,console,setTimeout,clearTimeout,Date:Clock});
  ref.setupTemplate();
  const rows = [];
  for (const [delay, command] of [
      [0,"START"], [9000,"CONFIRM_DONE"], [77000,"TICK"], [0,"PHASE_NOTE"], [0,"PAUSE"],
      [126000,"TICK"], [0,"RESUME"], [126000,"TICK"], [0,"CONFIRM_EVENT"], [451000,"TICK"],
      [5000,"CONFIRM_DONE"], [5000,"PREVIOUS"], [905000,"TICK"], ...[...Array(10)].flatMap(() => [[6000,"CONFIRM_DONE"],[60000,"TICK"]]),
      [0,"END_BREWDAY"]]) {
    timestamp += delay;
    if(command === "START") ref.startReference();
    else ref.commandPipeline({command,note:"Måling 76,5"});
    const values = ref.flow.get("brew_engine_lib").buildHaProjection(ref.flow.get("brew_state"), {});
    delete values.template;
    delete values.status.attributes.flow_version;
    rows.push({timestamp,command,values});
  }
  console.log(JSON.stringify(rows));
}
