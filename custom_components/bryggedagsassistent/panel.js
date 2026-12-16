// P1: only a view of the server clock and journal. No client-side brewing events.
const VERSION = "2026.12.16a2";
const PREFIX = "bryggedagsassistent/v1/";
const labels = {
  running:"Pågår", waiting_event:"Venter på punkt", waiting_confirmation:"Bekreft faseslutt",
  paused:"Pause", completed:"Fullført", ended:"Avsluttet", unfinished:"Ufullført",
  active:"Aktiv", overdue:"Overtid", waiting:"Ikke startet", waiting_end:"Ukjent slutt",
  reached:"Nådd", confirmed:"Bekreftet", due:"Forfalt", skipped:"Hoppet over", upcoming:"Planlagt",
  control:"Kontroll", warning:"Varsel", activity:"Oppgave", measurement:"Måling", addition:"Tilsetning",
  state_restored:"Gjenopprettet", noted:"Kommentar", started:"Startet", phase_opened:"Fasestart",
  phase_closed:"Faseslutt", resumed:"Fortsatt", operator_action:"Knapp", finished:"Fullført", aborted:"Avbrutt",
  applied:"Utført", ignored:"Ignorert dobbelttrykk", rejected:"Avvist", failed:"Feilet",
  confirm:"Bekreft punkt", pause:"Pause", resume:"Fortsett", next:"Neste fase", end:"Avslutt",
  start:"Start", note:"Lagre kommentar", ok:"OK", deviation:"Avvik", not_checked:"Ikke kontrollert"
};
const label = key => labels[key] || key;
const clock = ms => new Date(ms).toLocaleTimeString("nb-NO");
function duration(ms) {
  if (ms == null) return "–";
  const seconds = Math.ceil(Math.abs(ms) / 1000);
  const h = Math.floor(seconds / 3600);
  const mm = String(Math.floor(seconds / 60) % 60).padStart(2,"0");
  return (ms < 0 ? "−" : "") + (h ? h + ":" : "") + mm + ":" + String(seconds % 60).padStart(2,"0");
}
function el(tag, text, cls) {
  const element = document.createElement(tag);
  if (cls) element.className = cls;
  if (text != null) element.textContent = text;
  return element;
}
function card(parent, title) {
  const section = el("section");
  if (title) section.append(el("h2",title));
  parent.append(section);
  return section;
}

class BrewdayPanel extends HTMLElement {
  constructor() {
    super();
    this.root = this.attachShadow({mode:"open"});
    this.model = null;
    this.plans = [];
    this.epoch = 0;
    this.seq = 0;
    this.busy = false;
    this.lockUntil = 0;
    this.statusText = "";
    this.onLost = () => {
      this.online = false;
      this.epoch++;
      this.finishFirst?.();
      this.statusText = "Frakoblet – handlinger er sperret.";
      this.render();
    };
    this.onReady = () => this.connect();
  }
  set hass(value) {
    if (value?.user && !value.user.is_admin) {
      this.epoch++;
      this.cleanup();
      this.online = false;
      this._hass = null;
      this.conn = null;
      this.plans = [];
      this.model = this.openPlan = this.previewData = this.archive = this.journal = null;
      this.edited = this.note = this.importFile = this.importName = this.startCheck = this.pending = null;
      this.dirty = this.choosing = false;
      this.statusText = "Panelet krever administrator.";
      this.render();
      return;
    }
    const prior = this._hass;
    this._hass = value;
    if (value && this.isConnected && prior?.connection !== value.connection) this.connect();
  }
  connectedCallback() {
    if (this._hass) this.connect();
  }
  disconnectedCallback() {
    this.epoch++;
    this.cleanup();
    this.online = false;
  }
  cleanup() {
    this.finishFirst?.();
    this.finishFirst = null;
    this.conn?.removeEventListener?.("disconnected",this.onLost);
    this.conn?.removeEventListener?.("ready",this.onReady);
    if (this.unsubscribe) Promise.resolve(this.unsubscribe()).catch(() => {});
    this.unsubscribe = null;
    clearTimeout(this.unlock);
  }
  async call(name, payload) {
    const request = {type:PREFIX+name};
    if (payload !== undefined) request.payload = payload;
    const response = await this._hass.callWS(request);
    if (response?.code) throw new Error(response.message + (response.path ? " · " + response.path : ""));
    return response;
  }
  async connect() {
    this.cleanup();
    const epoch = ++this.epoch;
    this.seq = 0;
    this.model = null;
    this.online = false;
    this.conn = this._hass.connection;
    this.conn.addEventListener?.("disconnected",this.onLost);
    this.conn.addEventListener?.("ready",this.onReady);
    this.render();
    try {
      const ack = await this.call("hello",{api:1,panel_version:VERSION});
      if (!ack.compatible || ack.integration_version !== VERSION || ack.api !== 1)
        throw new Error("Ulik panelversjon. Last siden på nytt.");
      if (this.epoch !== epoch) return;
      let ready;
      const first = new Promise(resolve=>{ready=resolve;});
      this.finishFirst = ready;
      const off = await this.conn.subscribeMessage(msg => {
        ready();
        if (epoch !== this.epoch) return;
        if (msg.code) { this.statusText = msg.message; this.online=false; this.render(); return; }
        if (msg.stream_seq !== this.seq+1) { this.connect(); return; }
        this.seq = msg.stream_seq;
        const previous = this.model;
        this.model = msg;
        if (!this.online) return;
        if (previous?.active?.session_id !== msg.active?.session_id) this.journal=null;
        if (!msg.active && previous?.active) {
          this.startNew=false;
          if (!this.dirty) this.openPlan=null;
        }
        // Normal time updates leave editor, keyboard and focus intact.
        const v=msg.active;
        if (v && previous?.active && v.session_id===previous.active.session_id &&
            v.revision===previous.active.revision && v.status===previous.active.status &&
            msg.control.checked_ms===previous.control.checked_ms &&
            this.root.querySelector(".time") && this.phaseClock) {
          const target=v.points.find(p=>["upcoming","due"].includes(p.state));
          this.root.querySelector(".time").textContent=duration((target?.due_ms??v.phase_end_ms)-v.now_ms);
          for (const timer of v.timers) {
            const row=this.liveTimers.get(timer.timer_id);
            if (row) {
              row.value.textContent=duration(timer.value_ms);
              row.name.textContent=timer.text+" · "+label(timer.state);
            }
          }
          for (const p of v.points) {
            const element=this.liveDue.get(p.point.id);
            if (element) element.textContent="Til frist: "+duration(p.due_ms-v.now_ms);
          }
          this.phaseClock.textContent="Fase: "+duration(v.elapsed_ms)+" brukt · "+
            duration(v.phase_end_ms-v.now_ms)+" igjen";
          return;
        }
        this.render();
      },{type:PREFIX+"subscribe"},{resubscribe:false});
      if (epoch !== this.epoch) { off(); return; }
      this.unsubscribe = off;
      await first;
      if (this.finishFirst === ready) this.finishFirst = null;
      if (!this.seq || this.epoch!==epoch) return;
      if (this.model?.control?.gate?.activity!=="uncertain") {
        try { this.plans = await this.call("plans"); }
        catch (err) { this.statusText = err.message; this.plans=[]; }
      }
      if (this.pending) {
        const result = await this.call("receipt",{request_id:this.pending}).catch(() => null);
        this.statusText = result ? "Tidligere trykk: "+label(result.result) : "Uavklart svar. Kontroller historikken.";
        if (result) {
          this.pending = null;
          if (this.pendingOp==="publish" && result.result==="applied") {
            await this.select({template_id:result.resource_id,revision:result.revision});
            this.previewData=this.importFile=null;
          }
          if (this.pendingAction==="note" && result.result==="applied") this.note="";
        }
      } else this.statusText = "";
      if (this.dirty && !this.model?.active && this.openPlan) {
        try { await this.mark(true); }
        catch { this.statusText = "Planen er endret. Utkastet er bevart. Sammenlign før forkasting."; }
      }
      if (epoch !== this.epoch) return;
      this.online = true;
    } catch (err) {
      if (epoch === this.epoch) {
        this.statusText = err.message || "Kan ikke koble til.";
        this.online = false;
      }
    }
    this.render();
  }
  async perform(action) {
    if (this.busy) return;
    this.busy = true;
    this.statusText = "";
    try { await action(); }
    catch (err) { this.statusText = err.message || "Feil ved behandling."; }
    finally { this.busy = false; this.render(); }
  }
  button(parent, title, action, cls="", disabled=false) {
    const b = el("button", title, cls);
    b.disabled = disabled || !this.online;
    b.onclick = () => this.perform(action);
    parent.append(b);
    return b;
  }
  async write(operation, data) {
    if (!this.online || this.pending) throw new Error("Uavklart svar. Kontroller historikken før nytt trykk.");
    // getRandomValues is also available on a local HTTP dashboard.
    const request_id = Array.from(crypto.getRandomValues(new Uint8Array(16)),
      byte=>byte.toString(16).padStart(2,"0")).join("");
    this.pending = request_id;
    this.pendingOp = operation;
    this.pendingAction = data.action;
    let response;
    try {
      response = await this._hass.callWS({type:PREFIX+operation,payload:{...data,request_id}});
    } catch {
      this.online = false;
      this.render();
      if (this.conn?.connected!==false && this._hass) await this.connect();
      throw new Error(this.statusText || "Svar mangler. Kontroller historikken.");
    }
    if (response.code==="storage" || response.code==="unavailable") {
      this.online = false;
      await this.connect();
      throw new Error(this.statusText || "Uavklart svar. Kontroller historikken.");
    }
    this.pending = null;
    if (response.code) throw new Error(response.message);
    if (operation === "start") this.startCheck = response.control;
    const receipt = response.receipt || response;
    if (receipt.error) throw new Error(receipt.error.message);
    this.statusText = label(receipt.result) + " · revisjon " + receipt.revision;
    return receipt;
  }
  async preview(file) {
    if (!file) return;
    this.previewData = null;
    this.importFile = file;
    if (file.size > 5242880 || !file.name.toLowerCase().endsWith(".json"))
      throw new Error("Velg en JSON-fil på maks 5 MiB.");
    const res = await this._hass.fetchWithAuth("/api/"+PREFIX+"import",{
      method:"POST", headers:{"Content-Type":"application/json","X-Panel-Version":VERSION},body:file
    });
    const info = await res.json();
    if (!res.ok || info.code) throw new Error(info.message || "Kunne ikke lese filen.");
    this.previewData = info;
    this.importName = file.name.slice(0,-5);
  }
  async select(row) {
    this.openPlan = await this.call("plan",{template_id:row.template_id, revision:row.revision});
    this.edited = this.openPlan.plan.phases[0].duration_min;
    this.dirty = false;
    this.choosing = false;
  }
  async mark(dirty) {
    const p = this.openPlan;
    const echo=await this.call("draft",{template_id:p.template_id,base_revision:p.revision,dirty});
    if (echo.template_id!==p.template_id || echo.base_revision!==p.revision || echo.dirty!==dirty)
      throw new Error("Kladd ble ikke bekreftet for riktig revisjon.");
    this.dirty = dirty;
  }
  async save() {
    const p = this.openPlan;
    const candidate = structuredClone(p.plan);
    if (!Number.isInteger(this.edited) || this.edited < 0 || this.edited > 1440)
      throw new Error("Skriv hele minutter fra 0 til 1440.");
    candidate.phases[0].duration_min = this.edited;
    const result = await this.write("publish",{operation:"save",template_id:p.template_id,
      base_revision:p.revision,name:null,candidate});
    this.plans = await this.call("plans");
    await this.select({template_id:result.resource_id,revision:result.revision});
    this.statusText = "Lagret revisjon "+result.revision;
  }
  async begin(choice) {
    this.choosing = false;
    if (choice === "saved") await this.save();
    if (choice === "discarded") {
      this.plans = await this.call("plans");
      const current = this.plans.find(p=>p.template_id===this.openPlan.template_id);
      if (!current) throw new Error("Planen er ikke tilgjengelig. Utkastet er bevart.");
      const latest = await this.call("plan",{template_id:current.template_id,revision:current.revision});
      if (latest.revision !== this.openPlan.revision &&
          !confirm("Utkast: "+this.edited+" min. Lagret revisjon "+latest.revision+": "+
                   latest.plan.phases[0].duration_min+" min. Forkaste utkastet?")) return;
      await this.mark(false);
      await this.select(current);
    }
    const p = this.openPlan;
    try {
      await this.write("start",{template_id:p.template_id,template_revision:p.revision,draft_choice:choice});
    } catch (error) {
      if (choice === "saved") throw new Error("Revisjon "+p.revision+" lagret. "+error.message);
      throw error;
    }
    this.journal=null;
    this.startNew=false;
  }
  planning(main) {
    const library = card(main,"Velg bryggeplan");
    if (!this.plans.length) library.append(el("p","Ingen lagrede planer. Importer en template i format 1.0."));
    for (const row of this.plans)
      this.button(library,row.name+" · rev. "+row.revision,()=>this.select(row),"",this.dirty);
    this.button(library,"Oppdater liste",async()=>{this.plans=await this.call("plans");},"link");
    if (this.openPlan) {
      const p = this.openPlan;
      const area = card(main,p.name+" · rev. "+p.revision);
      const f = p.plan.phases[0];
      const input = el("input");
      input.type="number"; input.min="0"; input.max="1440"; input.value=this.edited;
      input.disabled=!this.dirty;
      input.oninput=()=>{this.edited=input.valueAsNumber;};
      const caption=el("label",f.title+" · minutter ");
      caption.append(input); area.append(caption);
      if (!this.dirty) this.button(area,"Rediger varighet",()=>this.mark(true));
      else {
        area.append(el("p","Ulagret utkast","warn"));
        this.button(area,"Lagre",()=>this.save());
        this.button(area,"Forkast utkast",async()=>{
          const rows=await this.call("plans");
          const current=rows.find(row=>row.template_id===p.template_id);
          if (!current) throw new Error("Planen er ikke tilgjengelig. Utkastet er bevart.");
          const latest=await this.call("plan",{template_id:current.template_id,revision:current.revision});
          if (!confirm("Forkaste "+this.edited+" min og åpne revisjon "+latest.revision+
                       " med "+latest.plan.phases[0].duration_min+" min?")) return;
          await this.mark(false); this.plans=rows; await this.select(current);
        });
      }
      if (!this.choosing) this.button(area,"Start brygging",()=>{
        if (this.dirty) this.choosing=true;
        else return this.begin("clean");
      },"primary");
      else {
        this.button(area,"Lagre og start",()=>this.begin("saved"),"primary");
        this.button(area,"Forkast og start med lagret versjon",()=>this.begin("discarded"));
        this.button(area,"Avbryt",()=>{this.choosing=false;});
      }
    }
    const box=card(main,"Importer JSON");
    const file=el("input");
    file.type="file"; file.accept=".json"; file.disabled=this.dirty;
    file.onchange=()=>this.perform(()=>this.preview(file.files[0]));
    box.append(file);
    if (!this.previewData && this.importFile) {
      box.append(el("p","Ikke lagret: "+this.importFile.name));
      this.button(box,"Les filen på nytt",()=>this.preview(this.importFile),"",this.dirty);
    }
    if (this.previewData) {
      const {candidate:p,changes}=this.previewData;
      box.append(el("p",this.importName+" · "+p.phases.length+" faser · "+
        p.phases.reduce((n,x)=>n+x.items.length,0)+" punkter · "+p.timers.length+" timere"));
      const log=el("details");
      log.append(el("summary","Importspor og merknader"));
      for (const c of changes) log.append(el("p",c.source+" → "+c.target+": "+c.message));
      box.append(log);
      this.button(box,"Lagre import",async()=>{
        const saved=await this.write("publish",{operation:"import",template_id:null,base_revision:null,
          name:this.importName,candidate:p});
        this.previewData=this.importFile=null;
        this.plans=await this.call("plans");
        await this.select({template_id:saved.resource_id,revision:saved.revision});
      },"primary",this.dirty);
    }
  }

  async command(v, action, point=null, note=null) {
    const mustAsk = action==="end" || (action==="next" && v.points.some(p=>["upcoming","due"].includes(p.state)));
    if (mustAsk && !confirm(action==="end" ? "Avslutt bryggingen?" : "Hoppe over uferdige fasepunkter?")) return;
    const result = await this.write("command",{session_id:v.session_id,revision:v.revision,
      phase_id:v.phase_id,attempt:v.attempt,action,point_id:point,note,confirmed:mustAsk,photos:[]});
    if (result.result === "applied" && action === "note") { this.note=""; this.statusText="Kommentar lagret."; }
    if (result.result === "applied" && action === "confirm") {
      this.statusText="Bekreftet: "+v.points.find(p=>p.point.id===point).point.name;
      this.lockUntil=performance.now()+2000;
      this.unlock=setTimeout(()=>this.render(),2010);
    }
  }
  brewing(main,v) {
    const phase=v.phases.find(p=>p.phase_id===v.phase_id);
    const top=card(main,phase.title);
    const left=v.phase_end_ms-v.now_ms;
    top.append(el("small",label(v.status)+" · fase "+v.phase_id+" · forsøk "+v.attempt));
    const todo=v.points.find(p=>["upcoming","due"].includes(p.state));
    const manual=v.points.find(p=>p.point.id===v.confirm_point_id);
    top.append(el("div",duration(todo ? todo.due_ms-v.now_ms : left),"time"));
    top.append(el("strong",todo ? todo.point.name : "Faseslutt"));
    this.phaseClock=el("p","Fase: "+duration(v.elapsed_ms)+" brukt · "+duration(left)+" igjen");
    top.append(this.phaseClock);
    this.liveDue=new Map();
    this.liveTimers=new Map();
    if (manual) this.button(top,"Bekreft fasepunkt · "+manual.point.name,
        ()=>this.command(v,"confirm",manual.point.id),"primary",performance.now()<this.lockUntil);
    for (const action of ["pause","resume","next","end"]) {
      if (v.allowed.includes(action))
        this.button(top,action==="next" ? "Neste fase" : label(action),()=>this.command(v,action),
                    action==="end" ? "danger" : "");
    }
    const grid=el("div",null,"columns");
    main.append(grid);
    const list=card(grid,"Fasepunkter");
    for (const p of v.points) {
      const row=el("div",null,"row "+p.state);
      const i=p.point;
      row.append(el("small",clock(p.due_ms)+" · "+label(i.type)+" · "+label(p.state)+
                       (i.requires_confirmation ? " · manuell" : " · automatisk")),
                 el("strong",i.id+". "+i.name),el("div",i.description));
      if (i.expected_value) row.append(el("b",i.expected_value));
      if (p.state==="upcoming" || p.state==="due") {
        const due=el("small","Til frist: "+duration(p.due_ms-v.now_ms));
        row.append(due);
        this.liveDue.set(i.id,due);
      }
      list.append(row);
    }
    const side=el("div");
    grid.append(side);
    if (v.allowed.includes("note")) {
      const notes=card(side,"Kommentar");
      const target=v.session_id+"/"+v.phase_id+"/"+v.attempt;
      if (target!==this.target) {
        this.target=target;
        this.point=todo?.point.id ?? v.points[0].point.id;
        this.note="";
      }
      const select=el("select");
      select.setAttribute("aria-label","Kommentarpunkt");
      for (const p of v.points) select.add(new Option(p.point.name,p.point.id));
      select.value=this.point;
      select.onchange=()=>{this.point=Number(select.value);};
      const message=el("textarea");
      message.placeholder="Noter observasjon";
      message.value=this.note;
      message.oninput=()=>{this.note=message.value;};
      notes.append(select,message);
      this.button(notes,"Lagre kommentar",()=>this.command(v,"note",this.point,this.note));
      if (v.last_note) notes.append(el("p","Sist lagret · "+clock(v.last_note.at_ms)+" · "+v.last_note.payload.note));
    }
    const timers=card(side,"Tidsmålinger");
    for (const t of v.timers) {
      const row=el("div",null,"row");
      const value=el("strong",duration(t.value_ms));
      const name=el("small",t.text+" · "+label(t.state));
      this.liveTimers.set(t.timer_id,{name,value});
      row.append(name,value);
      timers.append(row);
    }
    this.button(side,"Vis journal",()=>this.history(v.session_id));
  }
  async history(session_id) {
    this.journal=await this.call("history",{session_id});
  }
  system(main) {
    const details=el("details");
    details.open=!!this.tech;
    details.ontoggle=()=>{if (details.isConnected) this.tech=details.open;};
    details.append(el("summary","Teknisk · systemkontroll"));
    const c=this.model.control;
    details.append(el("p","Integrasjon "+c.integration_version+" · panel "+c.panel_version+
                         " · data "+(c.data_version??"ukjent")+" · siste kommando "+(c.last_command??"–")+
                         " · gjenoppretting "+c.restore_result));
    this.button(details,"Kontroller systemet",async()=>{await this.call("inspect");});
    for (const check of [c,this.startCheck].filter(Boolean)) {
      const bad=check.checks.filter(r=>r.status!=="ok");
      details.append(el("h3",(check.scope==="start"?"Siste startforsøk":"Lesekontroll")+" · "+
        clock(check.checked_ms)+" · "+(check.checks.length-bad.length)+"/"+check.checks.length+" OK"));
      for (const r of [...bad,...check.checks.filter(r=>r.status==="ok")]) {
        const row=el("div",null,"row");
        row.append(el("strong",r.check_id+" · "+r.source+" · "+label(r.status)+(r.blocks_start?" · sperrer start":"")),
                   el("div",r.method),el("small","Forventet: "+r.target),
                   el("div","Observert: "+(r.observed??"–")+" · "+r.conclusion));
        if (r.remedy) row.append(el("p",r.remedy,"warn"));
        details.append(row);
      }
    }
    main.append(details);
  }
  render() {
    // Keep the active editor and keyboard stable across server time updates.
    const focus=this.root.activeElement;
    const main=el("main");
    const header=el("header");
    header.append(el("h1","Bryggedag"),el("small",VERSION+" · "+(this.online?"Tilkoblet":"Frakoblet")));
    main.append(header);
    const status=el("p",this.statusText,"status");
    status.setAttribute("role","status");
    main.append(status);
    if (!this._hass) {
      // No private controls or retry after an explicit loss of access.
    } else if (!this.online || !this.model || !this.seq) {
      const retry=el("button","Koble til på nytt");
      retry.onclick=()=>this.connect();
      main.append(retry);
    } else {
      const state=this.model;
      if (this.pending)
        this.button(main,"Kontroller kvittering på nytt",()=>this.connect());
      for (const m of state.messages) main.append(el("p",m.source+" · "+
        (m.resolved_ms===null?"":"Tidligere: ")+m.message,m.resolved_ms===null?"warn":""));
      if (state.control.gate.activity==="uncertain" ||
          state.control.checks.slice(0,6).some(r=>r.blocks_start)) {
        main.append(el("h2","Uavklart lager – se Teknisk."));
      } else if (state.active) {
        this.brewing(main,state.active);
      } else {
        if (state.last_close && !this.startNew) {
          const last=state.last_close;
          const box=card(main,label(last.status));
          box.append(el("p","Sluttrapport bestilt – rapportvisning kommer senere."));
          this.button(box,"Vis journal",()=>this.history(last.session_id));
          this.button(box,"Ny bryggedag",()=>{this.startNew=true;this.journal=null;},"primary");
        } else this.planning(main);
        this.button(main,"Historikk",async()=>{this.archive=await this.call("archive");});
        for (const r of this.archive||[])
          this.button(main,label(r.category)+" · "+r.session_id.slice(0,8),()=>this.history(r.session_id));
      }
      if (this.journal) {
        const log=card(main,"Journal");
        this.button(log,"Lukk journal",()=>{this.journal=null;});
        for (const e of this.journal) {
          const p=e.payload;
          const context=e.phase_id ? " · fase "+e.phase_id+" / forsøk "+e.attempt+
            (e.point_id ? " / punkt "+e.point_id:"") : "";
          const extra=p.restored ? " · "+duration(p.restored.elapsed_ms)+" inn i fasen · avvik "+
            duration(p.restored.delta_ms) : p.note ? " · "+p.note :
            p.command ? " · "+label(p.command)+" · "+label(p.outcome):"";
          log.append(el("p",clock(e.at_ms)+" · "+label(e.kind)+context+extra,"row"));
        }
      }
      this.system(main);
    }
    const style=el("style",`
      :host{display:block;height:100%;overflow:auto;background:var(--primary-background-color,#f3f5f2);
        color:var(--primary-text-color,#152f30);font:16px/1.45 system-ui,sans-serif}
      *{box-sizing:border-box;overflow-wrap:anywhere}
      main{max-width:1060px;margin:auto;padding:16px 18px 60px}
      header{display:flex;align-items:center;justify-content:space-between;gap:10px}
      h1{font-size:1.5rem} h2{margin:0 0 6px;font-size:1.2rem}
      section,details{padding:18px;background:var(--card-background-color,white);
        border:1px solid var(--divider-color,#d9deda);border-radius:14px;margin:12px 0;min-width:0}
      .columns{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:14px}
      .columns>div{min-width:0}
      button,input,select,textarea{font:inherit;color:inherit;max-width:100%;border:1px solid #81938f;
        background:var(--card-background-color,white);padding:10px 13px;border-radius:9px;margin:6px 6px 6px 0;min-height:44px}
      textarea,select{width:100%;display:block}textarea{min-height:80px}
      button,summary{cursor:pointer;font-weight:600}
      button:disabled{opacity:.55;cursor:wait}button:focus-visible,button:hover{outline:2px solid #56978f}
      button.primary{background:#00695f;color:white;border-color:transparent}
      .danger{border-color:#c86b42}.time{font-size:2.6rem;line-height:1.25;font-weight:650;font-variant-numeric:tabular-nums}
      small,strong,label{display:block}small{opacity:.82}.row{padding:11px 0;border-top:1px solid var(--divider-color,#dde4df)}
      .row div,p{white-space:pre-wrap}.warn,.due{border-left:4px solid #d88716;padding-left:10px}
      .confirmed,.reached{border-left:4px solid #258c73;padding-left:10px}
      .status:not(:empty){padding:10px 14px;background:#197f7618;border-radius:9px}
      @media(max-width:700px){main{padding:6px 10px 40px}.columns{display:flex;flex-direction:column-reverse;gap:0}
        section{padding:13px}button{font-size:.96rem}}
    `);
    const active=focus?.tagName;
    const selection=active==="TEXTAREA" ? [focus.selectionStart,focus.selectionEnd] : null;
    this.root.replaceChildren(style,main);
    if (active==="TEXTAREA" || active==="SELECT") {
      const field=main.querySelector(active);
      field?.focus({preventScroll:true});
      if (selection && field) field.setSelectionRange(...selection);
    }
  }
}
if (!customElements.get("brewday-panel")) customElements.define("brewday-panel",BrewdayPanel);
