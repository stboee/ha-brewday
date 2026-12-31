"use strict";
// Pure template operations. Keep the schema 1.0 document separate from library metadata.
const TYPES={activity:'Aktivitet',control:'Kontroll',addition:'Tilsetning',measurement:'Måling',warning:'Varsel'};
const EVENTS={brew_start_actual:'Bryggestart (faktisk)',brew_end_effective:'Bryggeslutt (løpende)',brew_end_actual:'Bryggeslutt (faktisk)',phase_start_planned:'Fasestart (planlagt)',phase_start_actual:'Fasestart (faktisk)',phase_end_effective:'Faseslutt (løpende)',phase_end_actual:'Faseslutt (faktisk)',phasepoint_due:'Fasepunkt (plantid)',phasepoint_reached:'Fasepunkt passert',phasepoint_confirmed:'Fasepunkt bekreftet'};
const MODES={count_up:'Tell opp',count_down:'Tell ned'}, PAUSES={follow_pause:'Sett på pause',continue:'Fortsett'};
const REFS={phase_start:'Fasestart',phase_end:'Faseslutt'};
const serial=JSON.stringify, copy=o=>JSON.parse(serial(o)), pad=n=>String(n).padStart(2,'0');
const ordered=a=>[...a].sort((a,b)=>a.order_id-b.order_id), enabled=r=>r.enabled;
const numbers=Array.from({length:15},(_,k)=>k+1);
const due=(p,i)=>i.time.offset_min+(i.time.reference==='phase_end'?p.duration_min:0);
const byTime=p=>[...p.items].sort((a,b)=>due(p,a)-due(p,b)||a.order_id-b.order_id);
const kind=id=> id==='doc'?'doc':id.startsWith('timer_')?'timer':id.includes('_')?'point':'phase';
const label=r=>r?(r.title||r.name||r.text||'Uten navn'):'Mangler';
const head=id=>id.slice(0,2);
function find(d,id){
  if(id==='doc')return d;
  if(kind(id)==='timer')return d.timers.find(t=>t.id===id);
  const p=d.phases.find(p=>p.id===head(id));
  return kind(id)==='phase'?p:p?.items.find(i=>i.id===id);
}
function freshPhase(id,order_id){return {id,order_id,enabled:false,title:'',duration_min:0,items:[]}}
function freshTimer(id,order_id){return {id,order_id,enabled:false,text:'',mode:'count_down',pause_behavior:'follow_pause',
  start:{event:'brew_start_actual',ref_id:'',offset_min:0},end:{event:'brew_end_effective',ref_id:'',offset_min:0}}}
function freshPlan(){const out={schema_version:'1.0',note:'',phases:numbers.map(n=>freshPhase(pad(n),n)),timers:[]};
  Object.assign(out.phases[0],{title:'Ny fase',enabled:true});return out}
function newItem(){return {enabled:true,type:'activity',name:'Nytt fasepunkt',description:'',expected_value:'',time:{reference:'phase_start',offset_min:0},requires_confirmation:false}}
function updateOrder(a){a.forEach((r,k)=>r.order_id=k+1);return a}
function reorder(a,id,at){const b=ordered(a),from=b.findIndex(r=>r.id===id); if(from<0)return a;
  const [r]=b.splice(from,1);b.splice(at,0,r);return updateOrder(b)}
function links(d,id){const out=[];
  for(const t of d.timers)for(const side of ['start','end']){
    const ref=t[side].ref_id;
    if(ref===id||ref.startsWith(id+'_'))out.push({t,side,ref});
  }return out;
}
function nextPoint(p,d){
  const n=numbers.find(n=>!p.items.some(i=>i.id===p.id+'_'+pad(n))&&!links(d,p.id+'_'+pad(n)).length);
  const rank=numbers.findLast(n=>!p.items.some(i=>i.order_id===n));
  const max=Math.max(0,...p.items.map(i=>i.order_id));
  return n?{id:p.id+'_'+pad(n),order_id:max<15?max+1:rank}:null;
}
function nextPhase(d){return ordered(d.phases).find(p=>!p.enabled&&!p.title&&!p.items.length&&!p.duration_min&&!links(d,p.id).length)}
function nextTimer(d){
  const vacant=ordered(d.timers).find(t=>!t.enabled&&!t.text&&t.mode==='count_down'&&t.pause_behavior==='follow_pause'&&
    ['start','end'].every(k=>!t[k].ref_id&&!t[k].offset_min&&t[k].event===(k==='start'?'brew_start_actual':'brew_end_effective')));
  if(vacant)return vacant;
  const n=numbers.find(n=>!d.timers.some(t=>t.id==='timer_'+pad(n)));
  if(n)return freshTimer('timer_'+pad(n),numbers.find(r=>!d.timers.some(t=>t.order_id===r)));
}
function choices(d,t,event){
  const o={};
  if(event.startsWith('brew_'))return {'':'Hele bryggedagen'};
  for(const p of ordered(d.phases)){
    if(t.enabled&&!p.enabled)continue;
    if(event.startsWith('phase_'))o[p.id]=p.id+' · '+label(p);
    else for(const i of byTime(p))if(!t.enabled||i.enabled&&(event!=='phasepoint_confirmed'||i.requires_confirmation))o[i.id]=p.id+' · '+label(p)+' / '+label(i)+' ('+i.id+')';
  }return o;
}
function summary(d){
  const phases=ordered(d.phases).filter(enabled);
  return {phases,total:phases.some(p=>!Number.isInteger(p.duration_min)||p.duration_min<0||p.duration_min>1440)?null:phases.reduce((n,p)=>n+p.duration_min,0),points:phases.reduce((n,p)=>n+p.items.filter(enabled).length,0),timers:d.timers.filter(enabled).length};
}
const lengthOf=x=>[...x].length;
function inspect(d){
  const out=[];
  function issue(id,field,message,warn=false){out.push({id,field,message,warn})}
  function title(r,key,limit){
    if(r.enabled&&!r[key].trim())issue(r.id,key,'Skriv inn et navn eller deaktiver raden.');
    if(lengthOf(r[key])>limit)issue(r.id,key,'Navn kan ha inntil '+limit+' tegn.');
  }
  function interval(id,key,v,min=-1440){if(!Number.isInteger(v)||v<min||v>1440)issue(id,key,'Bruk hele minutter fra '+min+' til 1440.')}
  if(!d.phases.some(enabled))issue(d.phases[0].id,'enabled','Minst én fase må være aktiv.');
  if(lengthOf(d.note)>255)issue('doc','note','Notatet kan ha inntil 255 tegn.');
  for(const group of [ordered(d.phases),ordered(d.timers)]){
    const names=new Set();
    for(const r of group){
      const k='title' in r?'title':'text',name=r[k].trim().toLocaleLowerCase('nb');
      if(name&&names.has(name))issue(r.id,k,'Navnet brukes flere ganger. ID skiller radene.',true);
      names.add(name);title(r,k,120);
    }
  }
  for(const p of d.phases){
    interval(p.id,'duration_min',p.duration_min,0);
    for(const i of byTime(p)){
      title(i,'name',255);
      for(const key of ['description','expected_value'])if(lengthOf(i[key])>255)issue(i.id,key,'Feltet kan ha inntil 255 tegn.');
      interval(i.id,'time.offset_min',i.time.offset_min);
      if(!p.enabled||!i.enabled||!minutesOK(i.time.offset_min)||!Number.isInteger(p.duration_min)||!Number.isInteger(i.time.offset_min)||p.duration_min<0)continue;
      const m=due(p,i);
      if(m<0||m>p.duration_min)issue(i.id,'time.offset_min',m<0?(-m)+' min før fasestart.':(m-p.duration_min)+' min etter faseslutt.',true);
    }
  }
  for(const t of ordered(d.timers))for(const side of ['start','end']){
    const a=t[side],prefix=side==='start'?'Start':'Slutt';
    interval(t.id,side+'.offset_min',a.offset_min);
    if(!Object.hasOwn(choices(d,t,a.event),a.ref_id)){
      const target=find(d,a.ref_id);
      let why='Velg en gyldig referanse.';
      if(target&&a.ref_id&&(!target.enabled||!find(d,head(a.ref_id))?.enabled))why='Referansen '+a.ref_id+' er inaktiv.';
      else if(target&&a.event==='phasepoint_confirmed'&&!target.requires_confirmation)why='Punkt '+a.ref_id+' krever ingen bekreftelse.';
      issue(t.id,side+'.ref_id',prefix+' · '+why);
    }
  }
  hiddenDurationWarning(d,issue);
  if(d===doc)for(const t of d.timers)for(const msg of timeHints(t))issue(t.id,'end.event',msg,true);
  return out.sort((a,b)=>Number(a.warn)-Number(b.warn));
}
// Validate the untrusted file structure before rendering anything from it.
function readJSON(text){
  if(new Blob([text]).size>5242880)throw Error('Velg en fil på maks 5 MiB.');
  let d;try{d=JSON.parse(text)}catch{throw Error('Filen inneholder ugyldig JSON.')}
  const stack=[];
  for(const [token] of text.matchAll(/"(?:\\.|[^"\\])*"\s*:?|[{}]/g)){
    if(token==='{')stack.push(new Set());
    else if(token==='}')stack.pop();
    else if(token.endsWith(':')){
      const key=JSON.parse(token.slice(0,-1));
      if(stack.at(-1).has(key))throw Error('Dobbelt JSON-felt i filen.');
      stack.at(-1).add(key);
    }
  }
  return checkDoc(d);
}
function checkStructure(d){
  const need=(ok,msg)=>{if(!ok)throw Error(msg)};
  const obj=(o,keys,loc)=>need(o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(' ')===keys.split(' ').sort().join(' '),loc+' · ukjente eller manglende felt.');
  const str=v=>typeof v==='string'&&!/[\uD800-\uDFFF]/u.test(v);
  const validId=id=>str(id)&&/^(0[1-9]|1[0-5])$/.test(id);
  const isEnum=(o,v)=>str(v)&&Object.hasOwn(o,v);
  const num=n=>Number.isFinite(n)||n===null;
  function rows(a,prefix,loc,keys){
    need(Array.isArray(a)&&a.length<=15,loc+' · maks 15 rader.');
    const ids=new Set(),ranks=new Set();
    for(const r of a){
      obj(r,'id order_id enabled '+keys,loc);
      need(str(r.id)&&r.id.startsWith(prefix)&&validId(r.id.slice(prefix.length))&&!ids.has(r.id),loc+' · ugyldig eller duplisert ID.');
      need(numbers.includes(r.order_id)&&!ranks.has(r.order_id),loc+' · kontroller rekkefølgen.');
      need(typeof r.enabled==='boolean',loc+' · ugyldig status.');
      ids.add(r.id);ranks.add(r.order_id);
    }
  }
  obj(d,'schema_version note phases timers','Template');
  need(d.schema_version==='1.0'&&str(d.note),'Velg en template med skjema 1.0 og notatfelt.');
  rows(d.phases,'','Faser','title duration_min items');
  need(d.phases.length===15,'Skjema 1.0 krever 15 faseplasser, inkludert inaktive.');
  for(const p of d.phases){
    need(str(p.title)&&num(p.duration_min),'Ugyldige felt i fase '+p.id+'.');
    rows(p.items,p.id+'_','Fase '+p.id,'type name description expected_value time requires_confirmation');
    for(const i of p.items){
      obj(i.time,'reference offset_min',i.id);
      need([i.name,i.description,i.expected_value].every(str)&&isEnum(TYPES,i.type)&&typeof i.requires_confirmation==='boolean'&&isEnum(REFS,i.time.reference)&&num(i.time.offset_min),'Ugyldige felt i fasepunkt '+i.id+'.');
    }
  }
  rows(d.timers,'timer_','Timere','text mode pause_behavior start end');
  for(const t of d.timers){
    need(str(t.text)&&isEnum(MODES,t.mode)&&isEnum(PAUSES,t.pause_behavior),'Ugyldige felt i '+t.id+'.');
    for(const key of ['start','end']){
      const a=t[key];obj(a,'event ref_id offset_min',t.id);
      need(isEnum(EVENTS,a.event)&&str(a.ref_id)&&/^(?:(?:0[1-9]|1[0-5])(?:_(?:0[1-9]|1[0-5]))?)?$/.test(a.ref_id)&&num(a.offset_min),'Ugyldig kobling i '+t.id+'.');
    }
  }
  return d;
}

// Rendering helpers. Only predefined action names and checked identifiers are used in attributes.
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icons={
  box:'M4 5h6l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm-2 6h20',
  upload:'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 16V3m-5 5 5-5 5 5',
  download:'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 3v13m-5-5 5 5 5-5',
  moon:'M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  down:'m6 9 6 6 6-6',right:'m9 6 6 6-6 6',up:'m6 15 6-6 6 6',
  arrowup:'M12 20V4M5 11l7-7 7 7',arrowdown:'M12 4v16m-7-7 7 7 7-7',
  switch:'M3 7h17m-4-4 4 4-4 4m5 6H4m4 4-4-4 4-4',
  add:'M5 12h14m-7-7v14',close:'M6 6l12 12M6 18 18 6',
  undo:'M9 4 3 10l6 6M3 10h10a7 7 0 0 1 7 7v2',redo:'m15 4 6 6-6 6m6-6H11a7 7 0 0 0-7 7v2',
  save:'M5 3h11l5 5v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM8 3v6h8V3M7 21v-7h10v7',
  copy:'M11 8h8q2 0 2 2v9q0 2-2 2h-8q-2 0-2-2v-9q0-2 2-2ZM15 5V4q0-2-2-2H5Q3 2 3 4v9q0 2 2 2h1',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
  timer:'M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M9 2h6m-3 0v4m6 2 2-2m-8 8 3-4',
  layers:'m12 3 10 5-10 5L2 8l10-5Zm-10 9 10 5 10-5M2 16l10 5 10-5',
  list:'M9 5h12M9 12h12M9 19h12M2 5l1 1 2-2M2 12l1 1 2-2M2 19l1 1 2-2',
  note:'M5 3h14q2 0 2 2v10l-6 6H5q-2 0-2-2V5q0-2 2-2ZM15 21v-6h6M8 8h8m-8 4h5',
  alert:'M10.3 4.5a2 2 0 0 1 3.4 0l8 14A1.7 1.7 0 0 1 20 21H4a1.7 1.7 0 0 1-1.7-2.5ZM12 9v5m0 3v.1',
  check:'m4 12 5 5L20 6',checkcircle:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0m-14 0 3 3 5-6',
  edit:'m4 15 12-12q1-1 2 0l3 3q1 1 0 2L9 20l-6 1 1-6Zm10-10 5 5',
  grip:'M9 5v.1m0 7v.1m0 7v.1M15 5v.1m0 7v.1m0 7v.1',
  more:'M5 12v.1m7-.1v.1m7-.1v.1',trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 4v7m4-7v7',
  expand:'M5 9l7-6 7 6m-14 6 7 6 7-6',collapse:'M5 3l7 6 7-6M5 21l7-6 7 6',
  link:'M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2m2 6a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2',
  settings:'M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.2',
  restore:'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2'
};
const icon=(name,size=17)=>name?`<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${['more','grip'].includes(name)?3.5:1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`:'';
const btn=(a,g,text='',cls='',title=text,extra='')=>`<button type="button" data-a="${a}" class="${cls} ${text?'':'square'}" title="${esc(title)}" aria-label="${esc(title)}" ${extra}>${icon(g)}${text?'<span>'+esc(text)+'</span>':''}</button>`;
function opt(o,value,refs){
  const keys=Object.keys(o);
  if(refs){
    const order=ordered(doc.phases).flatMap(p=>[p.id,...byTime(p).map(i=>i.id)]);
    keys.sort((a,b)=>order.indexOf(a)-order.indexOf(b));
  }
  return keys.map(k=>`<option value="${esc(k)}" ${k===String(value)?'selected':''}>${esc(o[k])}</option>`).join('');
}
const plural=(n,s,m)=>n+' '+(n===1?s:m);
const timeStr=m=>m===null?'–':m>=60?Math.floor(m/60)+' t'+(m%60?' '+m%60+' min':''):m+' min';
const hhmm=m=>(m<0?'−':'')+pad(Math.floor(Math.abs(m)/60))+':'+pad(Math.abs(m)%60);
const offset=m=>m===null?'–':(m>0?'+':'')+String(m).replace('-','−');
const warnFor=id=>problems.filter(w=>w.id===id);
function badge(id,children=false){
  const rows=problems.filter(w=>w.id===id||children&&w.id.startsWith(id+'_'));
  if(!rows.length)return '';
  return btn(rows.length===1?'issue:'+problems.indexOf(rows[0]):'problems','alert','','problem '+(rows[0].warn?'':'error'),rows.length===1?rows[0].message:rows.length+' merknader');
}
const pathValue=(r,key)=>key.split('.').reduce((v,k)=>v[k],r);
const fieldKey=(r,key)=>'data-id="'+r.id+'" data-key="'+key+'"';
function field(r,key,text,spec='text',extra=''){
  const v=pathValue(r,key),bad=problems.find(w=>w.id===r.id&&w.field===key&&!w.warn);
  const attrs=fieldKey(r,key)+' aria-label="'+esc(text)+'" '+(bad?'aria-invalid="true" ':'')+extra;
  if(spec==='number')return stepper(r,key,text,attrs,v);
  const control=typeof spec==='object'?`<select ${attrs}>${opt(spec,v,key.endsWith('.ref_id'))}</select>`:spec==='textarea'?`<textarea rows="3" ${attrs}>${esc(v)}</textarea>`:`<input type="${spec}" ${attrs} value="${esc(v)}" autocomplete="off">`;
  return `<label class="field">${esc(text)}${control}</label>`;
}
function toggle(r,key,text,style=''){
  return `<label class="toggle ${style}" title="${esc(text)}"><input type="checkbox" ${fieldKey(r,key)} aria-label="${esc(text)}" ${r[key]?'checked':''}><span></span>${style.includes('mini')?'':esc(text)}</label>`;
}
// Schema 1.0 duration is a derived value. Anchors are relative to a boundary,
// not to their predecessor. A disabled phase keeps its source data until enabled.
const minutesOK=n=>Number.isInteger(n)&&Math.abs(n)<=1440;
const needMinutes=i=>i.time.reference==='phase_end'?-i.time.offset_min:i.time.offset_min;
function basis(p){
  const points=p.items.filter(enabled);
  const ok=points.filter(i=>minutesOK(i.time.offset_min));
  const mins=Math.max(0,...ok.map(needMinutes));
  return {mins,drivers:ok.filter(i=>needMinutes(i)===mins),valid:ok.length===points.length};
}
function applyDurations(d){
  for(const p of d.phases)if(p.enabled)p.duration_min=basis(p).mins;
  return d;
}
function numberOf(p){
  if(!p?.enabled)return '–';
  return pad(ordered(doc.phases).filter(enabled).findIndex(x=>x.id===p.id)+1);
}
function timeLabel(i){
  const n=i.time.offset_min;
  return !minutesOK(n)?'Ugyldig tidspunkt':Math.abs(n)+' min '+(n<0?'før ':'etter ')+(i.time.reference==='phase_end'?'faseslutt':'fasestart');
}
function sizeText(p){
  if(!p.enabled)return p.duration_min+' min lagret';
  const {mins,valid,drivers}=basis(p);
  if(!valid)return 'Kontroller tidsfeltene';
  return mins+' min · '+(drivers.length?drivers.map(i=>label(i)+' ('+timeLabel(i)+')').join(', '):'Ingen aktive fasepunkter');
}
function durationButton(p){
  return `<button type="button" class="duration" data-a="select:${p.id}" title="${esc(sizeText(p))}" aria-label="Se beregnet varighet for ${esc(label(p))}">${icon('clock',14)}<span>${p.enabled&&!basis(p).valid?'–':p.duration_min} <small>min</small></span></button>`;
}
function durationBox(p){
  const b=basis(p);
  return `<div class="durationbox">
  <div>${icon('clock',17)}<b>${p.enabled?'Beregnet varighet':'Lagret varighet'}</b><strong>${p.enabled&&!b.valid?'–':p.duration_min} min</strong></div>
  ${!p.enabled?'<p>Ved aktivering beregnes varigheten på nytt fra de aktive punktene.</p>':!b.valid?'<p>Rett ugyldige tidspunkt før lagring.</p>':!b.drivers.length?'<p>Ingen aktive punkter setter en varighet. Legg til et punkt for å gi fasen tid.</p>':
  '<p>'+(b.drivers.length===1?'Dette punktet':'Disse punktene')+' bestemmer varigheten.</p>'+b.drivers.map(i=>`<button data-a="time:${i.id}"><span>${esc(label(i))}<small>${timeLabel(i)}</small></span>${icon('right',14)}</button>`).join('')}
  </div>${p.enabled?btn('lastPoint:'+p.id,'add','Legg inn sluttpunkt','textonly','Nytt punkt regnet fra fasestart'):''}`;
}
function diffTimes(){
  return ordered(doc.phases).filter(p=>p.enabled&&find(docInput,p.id)?.enabled&&find(docInput,p.id).duration_min!==p.duration_min);
}
function showCalculation(){
  const changes=diffTimes();
  dialog('Automatisk fasevarighet',`<p>Hver aktiv fase varer akkurat lenge nok til å romme de aktive punktene. Vi sammenligner det seneste punktet etter start med det tidligste punktet før slutt. Den største avstanden bestemmer varigheten.</p>
    <div class="hintbox">En måling 45 min etter start gir 45 min. Skal mesken hvile i 15 min til, legger du inn «Mesk ferdig» 60 min etter start. Et punkt 0 min før slutt gir ingen ekstra tid.</div>
    <p>Faser uten aktive punkter får 0 min. Inaktive faser beholder tidligere verdier til de aktiveres.</p>
    ${changes.length?'<h3>Endret fra åpnet template</h3>':''}
    ${changes.map(p=>`<button class="librow" data-a="openPhase:${p.id}"><span><b>${esc(label(p))}</b><small>${find(docInput,p.id).duration_min} → ${p.duration_min} min</small></span>${icon('right')}</button>`).join('')}
    <h3>Alle aktive faser · ${timeStr(summary(doc).total)}</h3>
    ${ordered(doc.phases).filter(enabled).map(p=>`<button class="librow" data-a="openPhase:${p.id}"><span><b>${numberOf(p)} · ${esc(label(p))}</b><small>${esc(sizeText(p))}</small></span>${icon('right')}</button>`).join('')}`);
}
function stepper(r,key,text,attrs,value){
  const id='input-'+r.id+'-'+key.replace('.','-');
  return `<div class="field stepfield"><label for="${id}">${esc(text)}</label><div class="stepinput">
    <input id="${id}" type="number" min="-1440" max="1440" step="1" ${attrs} value="${esc(value)}" autocomplete="off">
    <div class="nudge">${btn('increment:'+r.id,'up','','','Øk med ett minutt','data-field="'+key+'"')+btn('decrement:'+r.id,'down','','','Reduser med ett minutt','data-field="'+key+'"')}</div>
  </div></div>`;
}
function nudge(el,delta){
  const input=el.closest('.stepinput').querySelector('input');
  const n=Number(input.value)||0;
  input.value=String(Math.min(1440,Math.max(-1440,Math.round(n)+delta)));
  editKey='';setField(input);editKey='';
  if(tab==='phases')$('#list').innerHTML=table();
}
function durationFeedback(p,i){
  if(!p.enabled||!i.enabled)return '';
  const b=basis(p);
  if(!b.valid)return 'Kontroller antall minutter.';
  return (b.drivers.includes(i)?'Bestemmer fasens lengde · ':'Fasevarighet · ')+b.mins+' min';
}
function hiddenDurationWarning(d,issue){
  for(const p of d.phases.filter(enabled)){
    if(!p.items.some(enabled))issue(p.id,'title','Ingen aktive punkter. Fasen får 0 min.',true);
  }
}
let docInput;


function count(n){return `<span class="count">${n}</span>`}
function mark(id){return kind(id)==='timer'?id.slice(6):id.replace('_','.')}
function statusInfo(){
  const n=problems.filter(x=>!x.warn).length,w=problems.length-n;
  const s=[n?plural(n,'feil','feil'):'',w?plural(w,'varsel','varsler'):''].filter(Boolean).join(' · ');
  return btn('problems',s?'alert':'checkcircle',s||'Ingen feil','status '+(n?'red':w?'amber':'fine'),'Åpne validering');
}
function timeline(){
  const {phases,total}=summary(doc);
  if(!phases.length||!total||tab!=='phases')return '';
  let elapsed=0;
  const chunks=phases.map((p,i)=>{
    const from=elapsed;elapsed+=Math.max(0,p.duration_min||0);
    const t=label(p),title=`${numberOf(p)} · ${t} · ${hhmm(from)}–${hhmm(elapsed)}`;
    const width=Math.max(0,p.duration_min)/total;
    const txt=width>.067?t.split(/ (?:av|og|til|i) /)[0]:numberOf(p);
    return `<button data-a="jump:${p.id}" title="${esc(title)}" aria-label="${esc(title)}" class="segment seg${i%12} ${head(pick)===p.id?'current':''}" style="flex:${Math.max(0,p.duration_min||0)} 1 0"><span>${esc(txt)}</span></button>`;
  }).join('');
  const interval=[5,10,15,30,60,120,180,240,360,720,1440,2880,5760].find(v=>total/v<=10)||5760;
  let ticks='';
  for(let m=0;m<total-interval*.6;m+=interval)ticks+=`<span style="left:${100*m/total}%">${hhmm(m)}</span>`;
  return `<div class="segments">${chunks}</div><div class="ticks">${ticks}<b>${hhmm(total)}</b></div>`;
}

// Only the parent Lovelace card knows the HA connection.
const pending=new Map();
let port,seq=0,initialised=false,context={locked:true},busy=false,ready=false,booting=false;
let files=[],lastDraft='',lastTheme;
const narrow=matchMedia('(max-width: 1020px)');
let dark=matchMedia('(prefers-color-scheme: dark)').matches;
let base={key:'',name:'',doc:freshPlan()},doc=copy(base.doc),name='',tab='phases',pick='doc',openSet=new Set();
const stem=f=>f.replace(/\.json$/i,'');
const asFile=s=>stem(s.trim()).normalize('NFKD').replace(/[øØ]/g,x=>x==='ø'?'o':'O')
 .replace(/[æÆ]/g,x=>x==='æ'?'ae':'Ae').replace(/[\u0300-\u036f]/g,'')
 .replace(/[^a-zA-Z0-9._-]+/g,'-').replace(/^[^a-zA-Z0-9]+|[._-]+$/g,'').slice(0,155)+'.json';
const occupied=(s,key='')=>files.some(f=>f!==key&&f.toLowerCase()===asFile(s).toLowerCase());
function uniqueName(n){let s=n,i=2;while(occupied(s))s=n.slice(0,110)+'-'+(i++);return s}
function rpc(op,payload={}){
  return new Promise((resolve,reject)=>{
    const id=++seq;
    const timer=setTimeout(()=>{pending.delete(id);reject(Error('Ingen svar fra HA. Kontroller biblioteket før du prøver å lagre på nytt.'))},20000);
    pending.set(id,{resolve,reject,timer});
    port.postMessage({kind:'request',id,op,payload});
  });
}
function gate(){
  const lock=context.locked;
  $('#gate').hidden=ready&&!lock;
  $('#gateText').textContent=lock?'Editoren er låst. Klargjør ny bryggedag før du redigerer. En eventuell kladd i denne fanen beholdes.':'Henter templater fra Home Assistant …';
  $('#retry').hidden=lock||busy;
  for(const el of $$('header,main')){el.hidden=!ready||lock;el.inert=busy||lock}
  if(lock){
    if(modal.open)dismiss();
    if(mobile.open)mobile.close();
    hideMenu();
  }
}
async function task(work){
  if(busy||context.locked)return;
  busy=true;gate();
  try{await work()}
  catch(error){
    if(!context.locked)dialog('Kontroller templaten','<p>'+esc(error.message)+'</p>'+(dirty?'<p>Kladden er beholdt. Bruk «Lagre som» for å beholde en separat kopi.</p>':''));
  }finally{busy=false;gate()}
}
function remember(){
  if(!port||!ready||context.locked)return;
  const state=dirty?serial({doc,base,docInput,name}):'';
  if(state!==lastDraft){
    lastDraft=state;port.postMessage({kind:'cache',draft:state?JSON.parse(state):null});
  }
}
const entryFrom=r=>({name:stem(r.file),key:r.file,doc:checkDoc(r.plan),rev:r.rev,ts:r.saved});
async function openFile(file){
  const r=await rpc('open',{file});
  load(entryFrom(r));
}
async function boot(cached){
  if(booting||ready||context.locked)return;
  booting=true;
  try{await task(async()=>{
    const catalog=await rpc('list');files=catalog.names;
    if(cached){
      checkDoc(cached.doc,true);checkDoc(cached.base.doc,true);checkDoc(cached.docInput,true);
      load(cached.base);
      doc=copy(cached.doc);docInput=cached.docInput;name=cached.name;
      toast('Ulagret kladd hentet fra denne fanen.');
    }else if(files.length)await openFile(files.includes(catalog.selected)?catalog.selected:files[0]);
    else load({name:'Ny template',key:'draft',doc:freshPlan()});
    ready=true;render();
    if(catalog.legacy_dirty)toast('En eldre HA-kladd må lagres eller forkastes før du kan skrive til biblioteket.');
  })}finally{booting=false}
}
let initialDraft=null;
function onPort({data}){
  if(data.id){
    const p=pending.get(data.id);if(!p)return;
    pending.delete(data.id);clearTimeout(p.timer);
    if(data.error)p.reject(Error(data.error));else p.resolve(data.result);
    return;
  }
  if(data.warning){toast(data.warning);return}
  if(data.init){initialised=true;initialDraft=data.draft}
  if(data.context){
    context=data.context;
    if(context.dark!==lastTheme){lastTheme=dark=context.dark;navbar()}
    gate();
    if(initialised&&!context.locked){
      if(!ready)boot(initialDraft);
      else stats();
    }
  }
}
function connect(e){
  if(e.source!==parent||e.data!=='brewday-editor'||!e.ports[0]||port)return;
  port=e.ports[0];port.onmessage=onPort;
  port.postMessage({kind:'ready'});
}
window.addEventListener('message',connect);
function library(){
  task(async()=>{
    const result=await rpc('list');files=result.names;
    dialog('Templatebibliotek',`<div class="libtools">${btn('new','add','Ny template','outline')}${btn('import','upload','Importer JSON eller ZIP','outline')}</div>
    <h3>Lagret i Home Assistant</h3>
    ${files.length?files.map((file,n)=>`<div class="libraryitem"><button class="librow" data-a="load:${n}">${icon('note',21)}<span><b>${esc(stem(file))}</b>
    <small>${[file===base.key?'Åpen i editoren':'',file===result.selected?'Valgt på Bryggedag':''].filter(Boolean).join(' · ')||esc(file)}</small></span>${icon('right')}</button>
    ${btn('remove:'+n,'trash','','danger','Slett fra biblioteket')}</div>`).join(''):'<p>Biblioteket er tomt.</p>'}
    ${result.invalid.map(x=>'<div class="alertbox">'+esc(x)+'</div>').join('')}
    <p>Velg template på Bryggedag før start. En separat sikkerhetskopi lagres før overskriving eller sletting.</p>
    <h3>Innebygd original</h3><button class="librow" data-a="sample">${icon('layers',21)}<span><b>IPL</b><small>Åpne en ny kopi av referansen fra 26.09.2026</small></span>${icon('right')}</button>`);
  });
}
function discard(){
  if(base.key==='draft')return unsafeSwitch(()=>{ready=false;lastDraft='';initialDraft=null;port.postMessage({kind:'cache',draft:null});boot(null)});
  unsafeSwitch(()=>task(()=>openFile(base.key)));
}
function sampleCopy(){
  unsafeSwitch(()=>task(async()=>{
    const {plan}=await rpc('sample');
    load({key:'draft',name:uniqueName('IPL'),doc:checkStructure(plan)});
    showCalculation();
  }));
}
function removeEntry(n){
  const file=files[n];
  if(file===base.key&&dirty)return dialog('Ulagrede endringer','<p>Lagre eller forkast kladden først.</p>');
  task(async()=>{
    const {rev}=file===base.key?base:await rpc('open',{file});
    confirmIt('Slette «'+stem(file)+'»?','<p>Filen fjernes fra Home Assistant. En sikkerhetskopi beholdes på serveren.</p>','Slett',()=>task(async()=>{
      const r=await rpc('delete',{file,rev});files=r.names;
      if(file===base.key){
        if(files.length)await openFile(files[0]);
        else load({key:'draft',name:'Ny template',doc:freshPlan()});
      }
      toast('Templaten er slettet.');
    }),true);
  });
}
function askName(title,initial,label,fn,allow=''){
  dialog(title,'<label class="field">Templatenavn<input id="libname" maxlength="155" value="'+esc(initial)+'" autocomplete="off"></label><p>Fil i Home Assistant</p><p id="fileName"></p>',label,(v,check)=>{
    const s=v.libname.trim(),file=asFile(s);
    if(check)return file==='.json'?'Bruk et navn med bokstaver eller tall.':occupied(s,allow)?'Navnet er i bruk. Velg et annet navn.':'';
    fn(stem(file));
  });
  const input=$('#libname');
  input.oninput=()=>$('#fileName').textContent=asFile(input.value);
  input.oninput();
}
function save(asNew){
  if(!validProcedures())return;
  if(problems.some(w=>!w.warn))return problemsView();
  const updating=base.key!=='draft'&&!asNew&&name===base.name;
  function commit(s){
    task(async()=>{
      const file=updating?base.key:asFile(s);
      const r=await rpc(updating?'save':'create',{file,rev:updating?base.rev:null,plan:wirePlan(),origin:{file:base.key,rev:base.rev}});
      files=r.names;
      base=entryFrom(r);name=base.name;doc=copy(base.doc);docInput=copy(doc);
      editKey='';render();
      toast('Lagret i Home Assistant · '+file);
    });
  }
  if(!updating)return askName(asNew?'Lagre som':'Ny fil i Home Assistant',uniqueName(asNew?name.slice(0,110)+'-kopi':name),'Lagre',commit);
  if(!dirty&&!diffTimes().length)return toast('Alle endringene er lagret.');
  if(diffTimes().length){
    const list=diffTimes().map(p=>'<li>'+esc(label(p))+' · '+find(docInput,p.id).duration_min+' → '+p.duration_min+' min</li>').join('');
    return confirmIt('Lagre med nye fasetider?', '<p>Disse tidene er beregnet fra aktive fasepunkter. En sikkerhetskopi beholdes.</p><ul>'+list+'</ul>','Lagre',()=>commit(name));
  }
  commit(name);
}

let showInactive=false,panel=true,problems=[],undoStack=[],redoStack=[],editKey='',dirty=false;
const mobile=$('#mobile'),modal=$('#modal');
mobile.addEventListener('close',()=>{if(!mobile.open)mobile.replaceChildren()});
const activePanel=()=>$('#list');
const dataFor=id=>id==='doc'?{id:'doc',note:doc.note}:find(doc,id);
const isShown=p=>p.enabled||showInactive||p.id===head(pick)||p.id===pick;
const visibleF=()=>ordered(doc.phases).filter(isShown);
const visibleT=()=>ordered(doc.timers).filter(t=>t.enabled||showInactive||t.id===pick);
let toastTimeout;
function toast(msg){
  $('#toast').textContent=msg;$('#toast').classList.add('on');clearTimeout(toastTimeout);
  toastTimeout=setTimeout(()=>$('#toast').classList.remove('on'),3700);
}
function navbar(){
  document.documentElement.dataset.theme=dark?'dark':'light';
  $('#nav').innerHTML=btn('library','box','Bibliotek','nav')+btn('backups','restore','Sikkerhetskopier','nav')+btn('import','upload','Importer','nav','Importer JSON eller ZIP')+btn('export','download','Eksporter','nav','Eksporter template')+'<i></i>'+btn('theme',dark?'sun':'moon','','',dark?'Bruk lys visning':'Bruk mørk visning');
}
function stats(){
  const s=summary(doc),locked=problems.some(w=>!w.warn);
  remember();
  const changed=diffTimes().length;
  const desc=dirty?'Ulagrede endringer':changed?'Nye fasetider':'Lagret i HA';
  const note=base.key!==context.selected&&context.selected&&context.selected!=='Ingen valgt'?'Valgt på Bryggedag · '+context.selected:'';
  const info=changed?'Nye fasetider gjelder fra neste lagring.':'';
  $('#notice').innerHTML=note||info?'<div class="hintbox">'+esc([note,info].filter(Boolean).join(' · '))+'</div>':'';
  $('#summary').innerHTML=`<div class="titleblock"><div class="titleline"><button class="title" data-a="rename" title="Endre templatenavn"><h1>${esc(name)}</h1>${icon('edit',16)}</button><span class="state ${dirty?'dirty':''}" title="${esc(base.key==='draft'?'Ikke lagret':base.key)}">${dirty?'':icon(base.key?'checkcircle':'box',14)}${desc}</span></div>
  <div class="stats"><span>${icon('clock')}${timeStr(s.total)}</span><span>${icon('layers')}${plural(s.phases.length,'fase','faser')}</span><span>${icon('list')}${plural(s.points,'fasepunkt','fasepunkter')}</span><span>${icon('timer')}${plural(s.timers,'timer','timere')}</span></div></div>
  <div class="tools">${btn('undo','undo','','','Angre (Ctrl+Z)',undoStack.length?'':'disabled')}${btn('redo','redo','','','Gjør om (Ctrl+Y)',redoStack.length?'':'disabled')}<i></i>
  ${btn('saveAs','copy','Lagre som','outline','Lagre som ny template')}${btn('save','save','Lagre','primary',locked?'Vis feil før lagring':'Lagre i Home Assistant (Ctrl+S)')}
  ${btn('menu:doc','more','','','Flere templatevalg')}</div>`;
  $('#track').innerHTML=timeline();
  const n=s.timers;
  $('#bar').innerHTML=`<div class="tabs" role="group" aria-label="Visning">${[['phases','layers','Faser','Faser og fasepunkter'],['timers','timer','Timere','Timere'],['note','note','Notat','Notat']].map(([t,g,s,l])=>`<button class="tab ${tab===t?'chosen':''}" data-a="tab:${t}" aria-pressed="${tab===t}">${icon(g)}<span>${s}</span>${t==='timers'?count(n):''}</button>`).join('')}</div>
  <div class="checks">${tab==='note'?'':`<label class="toggle"><input type="checkbox" id="show" ${showInactive?'checked':''}><span></span>Vis inaktive</label><i></i>`}${statusInfo()}</div>`;
}
function phaseRow(p){
  const expanded=openSet.has(p.id),focus=head(pick)===p.id,all=byTime(p);
  const visible=all.filter(i=>i.enabled||showInactive||pick===i.id);
  const linked=links(doc,p.id).filter(x=>x.ref===p.id);
  return `<article class="phase ${expanded?'expanded':''} ${focus?'selectedPhase':''}" id="row-${p.id}">
  <div class="phasebar ${!p.enabled?'off':''} ${pick===p.id?'focused':''}">
  <span class="handle" draggable="true" title="Dra for å flytte fase" data-drag="${p.id}">${icon('grip',16)}</span>
  <button data-a="fold:${p.id}" class="phaseName" aria-expanded="${expanded}" title="${esc(label(p))}">${icon(expanded?'down':'right',16)}<span class="number" title="Fast ID ${p.id}">${numberOf(p)}</span><strong class="ellipsis">${esc(label(p))}</strong></button>
  ${!p.enabled?'<span class="inactive">Inaktiv</span>':''}${linked.length?btn('links:'+p.id,'link','','dim','Vis tilknyttede timere'):''}${badge(p.id,true)}
  <span class="pointcount">${all.filter(enabled).length} <span>${all.filter(enabled).length===1?'punkt':'punkter'}</span></span>
  ${durationButton(p)}${btn('select:'+p.id,'edit','','dim editphase','Rediger fase '+p.id)}${btn('menu:'+p.id,'more','','dim','Valg for fase '+p.id)}</div>
  ${panel&&pick===p.id?inspector():""}${expanded?`<div class="items">
  <div class="itemrow legend"><span>Fasepunkt</span><span>Type</span><span>Forventet</span><span>Tidspunkt</span><span>Bekreft</span><span></span></div>
  ${visible.map(i=>pointRow(i,p)+(panel&&pick===i.id?inspector():"")).join('')}
  <div class="enditems">${btn('addPoint:'+p.id,'add','Nytt fasepunkt','textonly','Legg til fasepunkt i '+label(p))}${all.length>visible.length?btn('inactive','',plural(all.length-visible.length,'inaktivt skjult','inaktive skjult'),'hint','Vis inaktive fasepunkter'):''}</div></div>`:''}
  </article>`;
}
function pointRow(i,p){
  const active=pick===i.id,opts=i.time,has=links(doc,i.id).length,flag=warnFor(i.id).length;
  const when=opts.reference==='phase_start'?'start':'slutt';
  return `<div class="itemrow line ${active?'focused':''} ${i.enabled?'':'off'}" data-select="${i.id}" id="row-${i.id}">
    <div class="pointname"><button class="cell" data-a="select:${i.id}" title="${esc(i.id+' · '+label(i))}"><span class="node"></span><span class="ellipsis">${esc(label(i))}</span></button>
    ${has?btn('links:'+i.id,'link','','dim','Vis tilknyttede timere'):''}${!i.enabled?'<span class="inactive">Av</span>':''}</div>
    <div><span class="type ${i.type}">${TYPES[i.type]}</span></div>
    <span class="expect ellipsis" title="${esc(i.expected_value)}">${esc(i.expected_value||'–')}</span>
    <button class="when ${flag?'noted':''}" data-a="time:${i.id}" title="Rediger tidspunkt · ${hhmm(due(p,i))} fra fasestart">${flag?icon('alert',14):''}${offset(opts.offset_min)} min <span>fra ${when}</span></button>
    <label class="confirm" title="Krever bekreftelse"><input type="checkbox" aria-label="Krever bekreftelse · ${esc(label(i))}" ${fieldKey(i,'requires_confirmation')} ${i.requires_confirmation?'checked':''}></label>
    ${btn('menu:'+i.id,'more','','dim','Valg for fasepunkt '+i.id)}</div>`;
}
// The controls edit the original event, ref_id and offset_min fields only.
const eventText={
  brew_start_actual:['Faktisk start','Når du starter bryggedagen.'],
  brew_end_effective:['Beregnet slutt','Forventet slutt for hele bryggedagen. Oppdateres underveis og erstattes av faktisk slutt.'],
  brew_end_actual:['Faktisk slutt','Når bryggedagen er avsluttet. Tidspunktet er ukjent frem til da.'],
  phase_start_planned:['Planlagt start','Forventet start basert på forrige fase. Erstattes av faktisk start når fasen begynner.'],
  phase_start_actual:['Faktisk start','Når du går inn i denne fasen.'],
  phase_end_effective:['Beregnet slutt','Forventet faseslutt med oppdatert start og pauser. Brukes ofte til nedtelling.'],
  phase_end_actual:['Faktisk slutt','Når du forlater fasen. Tidspunktet er ukjent frem til da.'],
  phasepoint_due:['Planlagt tidspunkt','Når punktet skal utføres. Gir nedtelling selv om punktet må bekreftes.'],
  phasepoint_reached:['Passert','Automatisk registrert passering, eller manuell bekreftelse hvis punktet krever det.'],
  phasepoint_confirmed:['Bekreftet','Først når du kvitterer manuelt. Bare punkter som krever bekreftelse kan velges.']
};
const scopes={brew:['Bryggedag','clock'],phase:['Fase','layers'],phasepoint:['Fasepunkt','list']};
const groupOf=a=>a.event.split('_')[0];
const markerNames={start:'Start',end:'Slutt'};
const timerDraft=new Map();
const keyOf=(t,side)=>t.id+'-'+side;
function eventHelp(){
  dialog('Hendelser og referanser',`<p>Referansen bestemmer hvilken fase eller hvilket punkt du bruker. Hendelsen bestemmer når timeren starter eller slutter.</p>${Object.entries(scopes).map(([g,[n,ic]])=>`<h3>${icon(ic)} ${n}</h3>${Object.entries(eventText).filter(([k])=>k.startsWith(g+'_')).map(([,v])=>`<p><b>${v[0]}</b><br>${v[1]}</p>`).join('')}`).join('')}
  <h3>Eksempel med bitterhumle</h3><p>Kok begynner kl. 13.00 og varer 90 min. Bitterhumle skal tilsettes 60 min før slutt. Med «Planlagt tidspunkt» ser du kl. 13.20 at det er 10 min igjen. Med «Bekreftet» må timeren vente på kvittering.</p>
  <h3>Forskyvning</h3><p>−5 min gir et tidspunkt fem minutter før hendelsen. +5 min gir fem minutter etter. Et faktisk tidspunkt kan først brukes når hendelsen er registrert.</p>`);
}
function setScope(t,side,g){
  const a=t[side];if(groupOf(a)===g)return;
  checkpoint();
  const phase=head(a.ref_id)||timerDraft.get(keyOf(t,side));
  if(phase)timerDraft.set(keyOf(t,side),phase);
  a.event=g==='phasepoint'?'phasepoint_due':g==='phase'?(side==='start'?'phase_start_actual':'phase_end_effective'):(side==='start'?'brew_start_actual':'brew_end_effective');
  a.ref_id=(g==='phase'&&phase&&Object.hasOwn(choices(doc,t,a.event),phase))?phase:'';
  render();
}
function choosePointPhase(t,side,phase){
  if(t[side].ref_id&&head(t[side].ref_id)!==phase){
    checkpoint();t[side].ref_id='';
  }
  timerDraft.set(keyOf(t,side),phase);
  render();
}
function eventSelector(t,side){
  const a=t[side],g=groupOf(a),c=choices(doc,t,a.event);
  const chosenEvents=Object.fromEntries(Object.entries(eventText).filter(([k])=>k.startsWith(g+'_')).map(([k,[s]])=>[k,s]));
  const anchor=head(a.ref_id)||timerDraft.get(keyOf(t,side))||'';
  const type=markerNames[side];
  let refs='';
  if(g!=='brew'){
    const valid=ordered(doc.phases).filter(p=>p.enabled||!t.enabled);
    const phaseText=p=>numberOf(p)+' · '+label(p)+(p.enabled?'':' (inaktiv)');
    const options=valid.map(p=>`<option value="${p.id}" ${p.id===anchor?'selected':''}>${esc(phaseText(p))}</option>`).join('');
    if(g==='phasepoint'){
      const points=Object.keys(c).filter(id=>head(id)===anchor);
      const itemMap=Object.fromEntries(points.map(id=>[id,label(find(doc,id))+' · '+timeLabel(find(doc,id))]));
      itemMap['']=anchor?(points.length?'Velg fasepunkt …':'Ingen valgbare punkter'):'Velg fase først';
      if(a.ref_id&&!Object.hasOwn(itemMap,a.ref_id))itemMap[a.ref_id]='Ugyldig · '+a.ref_id;
      refs=`<div class="two anchors"><label class="field">Fase<select data-pointphase="${side}" data-timer="${t.id}" aria-label="${type} · Fase"><option value="">Velg fase …</option>${anchor&&!valid.some(p=>p.id===anchor)?'<option selected value="'+anchor+'">Inaktiv fase · '+anchor+'</option>':''}${options}</select></label>
        ${field(t,side+'.ref_id','Fasepunkt',itemMap)}</div>`;
    }else{
      const phases=Object.fromEntries(valid.map(p=>[p.id,phaseText(p)]));phases['']='Velg fase …';
      if(a.ref_id&&!Object.hasOwn(phases,a.ref_id))phases[a.ref_id]='Ugyldig · '+a.ref_id;
      refs=field(t,side+'.ref_id','Fase',phases);
    }
  }
  return `<section class="anchorEdit">
    <div class="sideHeading"><span class="signal ${side}"></span><h3>${type}</h3></div>
    <div class="group" role="group" aria-label="${type} · type referanse">${Object.entries(scopes).map(([s,[txt,glyph]])=>btn('scope:'+t.id,glyph,txt,s===g?'current':'',type+' · '+txt,`data-side="${side}" data-scope="${s}" aria-pressed="${s===g}"`)).join('')}</div>
    ${refs}<div class="eventFields">${field(t,side+'.event','Hendelse',chosenEvents)}${field(t,side+'.offset_min','Forskyvning (min)','number')}</div>
    <div class="explain">${icon('info',15)}<span>${eventText[a.event][1]}</span></div>
    </section>`;
}
function anchorInfo(t,side){
  const a=t[side],g=groupOf(a),k=a.event;
  const p=g!=='brew'&&a.ref_id?find(doc,head(a.ref_id)):null;
  const i=g==='phasepoint'&&a.ref_id?find(doc,a.ref_id):null;
  const ok=Object.hasOwn(choices(doc,t,k),a.ref_id)&&minutesOK(a.offset_min);
  const s=summary(doc);
  const from=p?s.phases.slice(0,s.phases.indexOf(p)).reduce((n,r)=>n+r.duration_min,0):0;
  let x=g==='brew'?(k==='brew_start_actual'?0:s.total):g==='phase'?from+(k.startsWith('phase_end')?(p?.duration_min||0):0):from+(p&&i?due(p,i):0);
  const obj=g==='brew'?'Bryggedag':!ok?'Velg referanse':g==='phase'?label(p):label(p)+' → '+label(i);
  const desc=eventText[k][0]+(a.offset_min?' · '+offset(a.offset_min)+' min':'');
  const words={
    brew_start_actual:'bryggestart',brew_end_actual:'faktisk bryggeslutt',brew_end_effective:'beregnet bryggeslutt',
    phase_start_planned:'planlagt start på',phase_start_actual:'faktisk start på',phase_end_effective:'beregnet slutt på',phase_end_actual:'faktisk slutt på',
    phasepoint_due:'planlagt tidspunkt for',phasepoint_reached:'registrert passering av',phasepoint_confirmed:'bekreftelse av'
  };
  const relative=a.offset_min?Math.abs(a.offset_min)+' min '+(a.offset_min<0?'før ':'etter '):'';
  const timing=ok&&i&&k==='phasepoint_due'?' ('+timeLabel(i)+' i «'+label(p)+'»)':'';
  const text=relative+words[k]+(g==='brew'?'':' «'+label(i||p)+'»')+timing;
  const calc=ok&&s.total!==null&&(!p||p.enabled&&basis(p).valid)&&(!i||i.enabled);
  return {obj,desc,text,minute:calc?x+a.offset_min:null,ok};
}
function timeHints(t){
  if(!t.enabled)return [];
  const a=anchorInfo(t,'start'),b=anchorInfo(t,'end'),out=[];
  if(!a.ok||!b.ok)return out;
  if(t.mode==='count_down'&&!['brew_end_effective','phase_end_effective','phase_start_planned','phasepoint_due'].includes(t.end.event))
    out.push('En nedtelling til en faktisk hendelse må vente til hendelsen registreres. Bruk planlagt tidspunkt eller beregnet slutt for å se tiden som gjenstår.');
  if(a.minute!==null&&b.minute!==null&&a.minute>b.minute)out.push('I planen ligger slutt før start. Kontroller referanser og forskyvninger.');
  if([t.start,t.end].some(a=>a.offset_min<0&&/(actual|confirmed|reached)$/.test(a.event)))out.push('En negativ forskyvning fra en faktisk hendelse kan først beregnes etter registrering.');
  return out;
}
function summaryPair(t){
  return ['start','end'].map(side=>{
    const x=anchorInfo(t,side);
    return `<div class="anchor"><b>${esc(x.obj)}</b><small>${esc(x.desc)}</small></div>`;
  }).join(icon('right',15));
}
function timerPreview(t){
  const a=anchorInfo(t,'start'),b=anchorInfo(t,'end'),s=summary(doc);
  if(!a.ok||!b.ok||a.minute===null||b.minute===null)return '<div class="hintbox">Velg gyldig start og slutt for å se intervallet i bryggeplanen.</div>';
  const span=b.minute-a.minute;
  const left=Math.min(0,a.minute,b.minute),right=Math.max(s.total,a.minute,b.minute,left+1);
  const pct=v=>100*(v-left)/(right-left);
  let cursor=0;
  const lines=s.phases.map(p=>{
    const pos=cursor;cursor+=p.duration_min;
    return `<span title="${esc(label(p))} · ${p.duration_min} min" style="left:${pct(pos)}%;width:${pct(cursor)-pct(pos)}%"></span>`;
  }).join('');
  const text=(t.mode==='count_down'?'Teller ned':'Teller opp')+' fra '+a.text+' til '+b.text+'. '+(t.pause_behavior==='follow_pause'?'Følger bryggepausene.':'Fortsetter under bryggepauser.');
  return `<div class="planView">
    <div class="narrative">${icon('timer',18)}<span>${esc(text)}</span></div>
    <div class="scaleTitle">Planlagt intervall · tid fra bryggestart <strong>${span>=0?timeStr(span):'Kontroller tidene'}</strong></div>
    <div class="rail" aria-hidden="true">${lines}<div class="range ${span<0?'reverse':''}" style="left:${pct(Math.min(a.minute,b.minute))}%;width:${Math.abs(pct(b.minute)-pct(a.minute))}%"></div></div>
    <div class="ends"><span><span class="signal start"></span>Start · ${hhmm(a.minute)}</span><span><span class="signal end"></span>Slutt · ${hhmm(b.minute)}</span></div></div>`;
}
function timerRow(t){
  const show=pick===t.id&&panel;
  return `<article class="timerline ${show?'opened':''} ${t.enabled?'':'off'}" id="row-${t.id}">
    <div class="timerbar"><button data-a="foldTimer:${t.id}" aria-expanded="${show}">${icon(show?'down':'right',16)}<span class="number">${mark(t.id)}</span><strong class="ellipsis">${esc(label(t))}</strong></button>
    ${t.enabled?'':'<span class="inactive">Inaktiv</span>'}<span class="tbadge">${badge(t.id)}</span><span class="type activity">${icon(t.mode==='count_down'?'arrowdown':'arrowup',14)}${MODES[t.mode]}</span>${btn('menu:'+t.id,'more','','dim','Valg for timer '+mark(t.id))}</div>
    ${show?`<div class="timerContents">
      <div class="tSettings">${field(t,'text','Navn')}${field(t,'mode','Retning',MODES)}${field(t,'pause_behavior','Ved bryggepause',PAUSES)}${toggle(t,'enabled','Aktiv')}</div>
      <div class="anchorsWrap">${eventSelector(t,'start')}${eventSelector(t,'end')}</div>
      <div class="timerProblems">${errors(t.id)}</div><div class="previewSlot">${timerPreview(t)}</div>
      <div class="timerFooter">${btn('eventHelp','info','Om hendelser','textonly')}${btn('copy:'+t.id,'copy','Kopier','textonly')}${btn('delete:'+t.id,'trash','','danger','Slett timer')}${btn('foldTimer:'+t.id,'check','Ferdig','outline')}</div>
    </div>`:`<div class="pair" data-select="${t.id}">${summaryPair(t)}</div>`}</article>`;
}
function updateTimerFields(t){
  const el=$('#row-'+t.id);if(!el)return;
  el.querySelector('strong.ellipsis').textContent=label(t);
  el.querySelector('.previewSlot').innerHTML=timerPreview(t);
  el.querySelector('.timerProblems').innerHTML=errors(t.id);
  el.querySelector('.tbadge').innerHTML=badge(t.id);
}


function table(){
  const phases=tab==='phases',all=visibleF().every(p=>openSet.has(p.id));
  if(tab==='note'){
    return `<section class="card note"><h2>Templatenotat</h2><p>Et felles notat som følger med i JSON-filen.</p>${field(dataFor('doc'),'note','Notat','textarea','placeholder="Skriv inn et notat om bryggedagen …"')}<div id="chars">${lengthOf(doc.note)} / 255 tegn</div><div id="noteerrors">${errors('doc')}</div></section>`;
  }
  return `<div class="card sheet"><div class="sheetbar">
    <h2>${phases?'Faser og fasepunkter':'Timere'}</h2><div>
    ${phases?btn('calculation','clock',diffTimes().length?plural(diffTimes().length,'endret fasetid','endrede fasetider'):'Automatisk tid','smallbtn autoBadge','Se hvordan fasetidene beregnes'):btn('eventHelp','info','Hendelser','smallbtn','Forklar hendelser og referanser')}
    ${phases?btn('expand',all?'collapse':'expand',all?'Lukk alle':'Åpne alle','smallbtn'):''}
    ${btn(phases?'addPhase':'addTimer','add',phases?'Ny fase':'Ny timer','outline newrow')}</div></div>
    ${phases?visibleF().map(phaseRow).join(''):visibleT().map(timerRow).join('')}
    ${(phases?visibleF():visibleT()).length?'':'<div class="empty">Ingen aktive rader. Legg til en ny eller vis inaktive.</div>'}</div>`;
}
function errors(id){
  const group=warnFor(id);return group.map(x=>`<div class="alertbox ${x.warn?'':'red'}">${icon('alert',16)}${esc(x.message)}</div>`).join('');
}
function linkButtons(id){
  const refs=links(doc,id);
  return refs.length?`<div class="section">Tilknyttede timere</div>${refs.map(l=>btn('select:'+l.t.id,'link',label(l.t)+' · '+(l.side==='start'?'start':'slutt'),'textonly')).join('')}`:'';
}
function inspector(){
  const r=find(doc,pick);if(!r||pick==='doc')return '';
  const k=kind(pick),p=k==='point'?find(doc,head(pick)):null;
  const what={point:'Fasepunkt',phase:'Fase',timer:'Timer'}[k];
  let fields='';
  if(p)fields=`${field(r,'name','Navn')}${field(r,'type','Type',TYPES)}
    <div class="two">${field(r,'time.reference','Tidsreferanse',REFS)}${field(r,'time.offset_min','Minutter (+/−)','number')}</div>
    <div class="calctime">${icon('clock',14)}<span id="calc">${calc(p,r)}</span></div>
    <button class="driver" data-a="select:${p.id}">${icon('clock',15)}<span id="durationFeedback">${durationFeedback(p,r)}</span>${icon('right',13)}</button>
    ${field(r,'description','Beskrivelse','textarea')}${field(r,'expected_value','Forventet verdi')}
    <div class="checkrow">${toggle(r,'requires_confirmation','Krever bekreftelse')}</div>${linkButtons(pick)}`;
  if(k==='phase')fields=`${field(r,'title','Fasenavn')}${durationBox(r)}
    <div class="section">Rekkefølge</div><div class="steps">${btn('up:'+pick,'arrowup','Flytt opp','outline','Flytt fase opp',canStep(pick,-1)?'':'disabled')}${btn('down:'+pick,'arrowdown','Flytt ned','outline','Flytt fase ned',canStep(pick,1)?'':'disabled')}</div>
    <div class="hintbox">Rekkefølge ${r.order_id} · Fast ID ${pick}<br>Fasen beholder ID og timerkoblinger når den flyttes.</div>
    ${linkButtons(pick)}${btn('addPoint:'+pick,'add','Nytt fasepunkt','textonly')}`;

  return `<section class="card inspector">
    <div class="inspectorhead"><h2>${what} <span title="Fast ID ${pick}">${k==='phase'?numberOf(r):r.enabled&&p.enabled?numberOf(p)+'.'+pad(byTime(p).filter(enabled).findIndex(i=>i.id===pick)+1):'Inaktiv'}</span></h2>${btn('closepanel','close','','dim','Lukk detaljvisning')}</div>
    <div class="inner"><div class="subtitle"><span class="ellipsis">${p?esc(p.title||'Uten fasenavn'):k==='timer'?'Tidsstyring':'Faseinnstillinger'}</span>${toggle(r,'enabled','Aktiv')}</div>
    <div id="localerrors">${errors(r.id)}</div>${fields}</div>
    ${procedureForm(r)}<div class="actionrow">${btn('copy:'+pick,'copy','Kopier','textonly')}${p?btn('move:'+pick,'switch','Flytt','textonly'):''}${btn('delete:'+pick,'trash','','danger','Slett '+what.toLowerCase())}${narrow.matches?btn('closepanel','check','Ferdig','primary'):''}</div>
    </section>`;
}
function calc(p,r){
  const n=due(p,r);if(r.time.offset_min===null||p.duration_min===null)return 'Fyll ut tidspunktet.';
  return (n<0?-n+' min før start':n+' min fra start')+' · '+(n===p.duration_min?'ved faseslutt':Math.abs(p.duration_min-n)+' min '+(n>p.duration_min?'etter':'før')+' slutt');
}
function render(){
  applyDurations(doc);
  const prev=activePanel().querySelector('.inspector')?.scrollTop||0;
  dirty=serial(doc)!==serial(base.doc)||base.name!==name||base.key==='draft';
  problems=inspect(doc);
  if(!find(doc,pick)){pick='doc';panel=false}
  stats();
  $('#list').innerHTML=table();
  const insp=activePanel().querySelector('.inspector');
  if(insp)insp.scrollTop=prev;
}
function select(id,opts={}){
  const item=find(doc,id);if(!item)return;
  pick=id;panel=true;
  tab=id==='doc'?'note':kind(id)==='timer'?'timers':'phases';
  if(kind(id)==='point'||kind(id)==='phase'&&opts.expand)openSet.add(head(id));
  render();
  const pane=activePanel().querySelector('.inspector');if(pane)pane.scrollTop=0;
  if(opts.reveal||tab==='timers'||tab==='phases')$('#row-'+id)?.scrollIntoView({block:'start'});
  if(opts.focus)focusField(id,opts.focus);
}
function focusField(id,k){
  const parent=(id==='doc'||kind(id)==='timer')?$('#list'):activePanel();
  const el=parent.querySelector('[data-id="'+id+'"][data-key="'+k+'"]');
  if(el){el.focus({preventScroll:true});el.scrollIntoView({block:'nearest'});if(el.tagName==='INPUT'&&el.type!=='checkbox')el.select()}
}

// History and form events
function state(){return {doc:copy(doc),name,pick,tab,expanded:[...openSet],panel,showInactive}}
function checkpoint(key=''){
  if(!key||key!==editKey){
    undoStack.push(state());if(undoStack.length>80)undoStack.shift();
    redoStack=[];
  }editKey=key;
}
function historyStep(back){
  const from=back?undoStack:redoStack,to=back?redoStack:undoStack;
  if(!from.length)return;
  to.push(state());let s=from.pop();
  ({doc,name,pick,tab,panel,showInactive}=s);openSet=new Set(s.expanded);editKey='';render();
  toast(back?'Endringen er angret.':'Endringen er gjort om.');
}
function setField(el){
  if(busy||context.locked)return;
  const {id,key}=el.dataset,r=find(doc,id);
  if(!key||!r)return;
  const parts=key.split('.'),last=parts.pop(),target=parts.reduce((v,k)=>v[k],r);
  const v=el.type==='checkbox'?el.checked:el.type==='number'?(el.value===''?null:el.valueAsNumber):el.value;
  if(v===target[last])return;
  const continuous=el.type!=='checkbox'&&el.tagName!=='SELECT';
  checkpoint(continuous?id+'/'+key:'');
  target[last]=v;
  applyDurations(doc);
  if(last==='event'){
    if(target.ref_id)timerDraft.set(keyOf(r,parts[0]),head(target.ref_id));
    const refs=choices(doc,r,v);
    if(v.startsWith('brew_')||!Object.hasOwn(refs,target.ref_id))target.ref_id='';
  }
  if(!continuous){
    if(key==='enabled'&&!v)showInactive=true;
    const inList=el.closest('#list');render();
    if(inList)$('#list').querySelector('[data-id="'+id+'"][data-key="'+key+'"]')?.focus({preventScroll:true});
    else activePanel().querySelector('[data-id="'+id+'"][data-key="'+key+'"]')?.focus({preventScroll:true});
    return;
  }
  dirty=serial(doc)!==serial(base.doc)||base.name!==name||base.key==='draft';
  problems=inspect(doc);stats();
  if(tab==='timers')updateTimerFields(r);
  else if(tab==='note'){$('#chars').textContent=lengthOf(doc.note)+' / 255 tegn';$('#noteerrors').innerHTML=errors('doc')}
  else if(tab==='phases'){
    const phase=find(doc,head(id));
    const old=$('#row-'+phase.id+' .phasebar .duration');
    if(old)old.outerHTML=durationButton(phase);
    if(kind(id)==='point'){
      const row=$('#row-'+id);if(row)row.outerHTML=pointRow(r,phase);
      if($('#durationFeedback'))$('#durationFeedback').textContent=durationFeedback(phase,r);
      if($('#calc'))$('#calc').textContent=calc(phase,r);
    }else{
      const title=$('#row-'+id+' .phaseName .ellipsis');if(title)title.textContent=label(r);
    }
    if($('#localerrors'))$('#localerrors').innerHTML=errors(id);
  }
  el.setAttribute('aria-invalid',String(warnFor(id).some(w=>w.field===key&&!w.warn)));
}
let refreshing=0;
function finishField(el){if(el.dataset?.key)editKey=""}
document.addEventListener('input',e=>{if(e.target.dataset.key)setField(e.target)});
document.addEventListener('change',e=>{
  const el=e.target;
  if(el.dataset.pointphase){choosePointPhase(find(doc,el.dataset.timer),el.dataset.pointphase,el.value);return}
  if(el.id==='show'){
    showInactive=el.checked;
    if(!showInactive&&pick!=='doc'&&(!find(doc,pick)?.enabled||kind(pick)==='point'&&!find(doc,head(pick))?.enabled)){pick='doc';panel=false}
    render();
  }else if(el.dataset.key&&el.isConnected)setField(el);
});
document.addEventListener('focusout',e=>finishField(e.target));
narrow.addEventListener('change',()=>{
  hideMenu();
  if(ready&&!context.locked)render();
});
// Dialogs
let onSubmit=null;
function dismiss(){modal.close();onSubmit=null}
function dialog(title,html,ok='',action=null,danger=false){
  onSubmit=action;
  modal.innerHTML=`<div class="dialogtop"><h2 id="dlgtitle">${esc(title)}</h2>${btn('dismiss','close','','dim','Lukk')}</div><div class="dialogbody">${html}<div id="message" class="error" role="alert"></div></div>${ok?'<div class="dialogbuttons">'+btn('dismiss','','Avbryt','outline')+btn('ok','',ok,danger?'destructive':'primary')+'</div>':''}`;
  if(!modal.open)modal.showModal();
  const el=modal.querySelector('input,select');if(el){el.focus();if(el.tagName==='INPUT')el.select()}
  modal.querySelector('.dialogbody').scrollTop=0;
}
function accept(){
  const fn=onSubmit;if(!fn)return;
  const values=Object.fromEntries([...modal.querySelectorAll('input,select')].map(el=>[el.id,el.value]));
  const err=fn(values,true);if(err){$('#message').textContent=err;return}
  dismiss();fn(values,false);
}
function confirmIt(title,body,ok,act,danger=false){
  dialog(title,body,ok,(_,check)=>{if(!check)act()},danger);
}
function unsafeSwitch(next){
  if(!dirty){dismiss();next();return}
  confirmIt('Forkaste ulagrede endringer?','<p>Du har endringer i «'+esc(name)+'». Lagre dem først hvis du vil beholde dem.</p>','Forkast og fortsett',next,true);
}
function problemsView(){
  const errors=problems.filter(w=>!w.warn),warns=problems.filter(w=>w.warn);
  const rows=(a,kind)=>a.map(w=>{
    const r=find(doc,w.id),p=w.id==='doc'?'Notat':(w.id.startsWith('timer_')?'Timer ':'')+mark(w.id)+' · '+label(r);
    return `<button class="reportline" data-a="issue:${problems.indexOf(w)}"><span class="${kind}">${icon('alert',18)}</span><span><strong>${esc(p)}</strong><small>${esc(w.message)}</small></span>${icon('right',15)}</button>`;
  }).join('');
  dialog('Kontroll av template',(!problems.length?'<p>Alle kontrollene er bestått.</p>':'')+
    (errors.length?'<h3 class="error">'+errors.length+' feil må rettes før lagring og eksport</h3>'+rows(errors,'error'):'')+
    (warns.length?'<h3>'+plural(warns.length,'varsel','varsler')+'</h3><p>Du kan beholde disse verdiene. Velg et punkt for å se eller endre det.</p>'+rows(warns,'warn'):''));
}
function goProblem(n){
  const w=problems[n];dismiss();if(!w)return;
  if(w.id!=='doc'&&(!find(doc,w.id)?.enabled||kind(w.id)==='point'&&!find(doc,head(w.id)).enabled))showInactive=true;
  select(w.id,{expand:true,reveal:true,focus:w.field});
}
const help=()=>dialog('Om templateeditoren',`<p>Editoren skriver til templatebiblioteket i Home Assistant. Den er låst fra bryggestart til en ny bryggedag er klargjort.</p>
<h3>Faser og punkter</h3><p>Åpne en fase ved å trykke på navnet. Velg en rad for å redigere et punkt. Du kan dra en fase med håndtaket eller bruke menyen for å flytte den. Fasenumrene følger de aktive fasene i vist rekkefølge. Faste ID-er bevares i filen, også ved flytting.</p><h3>Automatisk varighet</h3><p>Trykk på varigheten for å se hva som bestemmer den. Bruk «Legg inn sluttpunkt» for å forlenge en fase med en aktivitet regnet fra fasestart. Bruk klokkeknappen over fasene for å sammenligne med den sist åpnede eller lagrede filen.</p>
<p>Et positivt tall gir minutter etter valgt referanse. Et negativt tall gir minutter før referansen. Punktene sorteres etter planlagt tid når du forlater feltet. Ved lik tid brukes prioriteten i filen.</p>
<h3>Filer og lagring</h3><p>Lagre skriver hele templaten til HA. Lagre som oppretter en separat fil. Et endret navn oppretter også en ny fil. Velg riktig fil på Bryggedag før start. Kladden beholdes i denne fanen ved navigering. Lagre eller eksporter før du lukker fanen. En annen bruker kan ikke overskrive en nyere fil med en eldre versjon.</p>
<p>Skjema 1.0 har 15 faseplasser, maks 15 punkter i hver fase og 15 timere. Inaktive rader beholdes. En ubrukt plass må være tom før den kan fylles automatisk.</p>
<h3>Hurtigtaster</h3><p>Ctrl+S lagrer. Ctrl+Z angrer. Ctrl+Y eller Ctrl+Shift+Z gjør om. Du kan også bruke ⌘. Esc lukker menyer og detaljvisning.</p>`);
function load(entry){
  if(mobile.open)mobile.close();
  docInput=copy(entry.doc);timerDraft.clear();
  base={...entry,doc:applyDurations(copy(entry.doc))};doc=copy(base.doc);name=entry.name;tab='phases';showInactive=false;undoStack=[];redoStack=[];editKey='';
  const p=doc.phases.find(p=>p.id==='02'&&p.enabled&&p.title==='Innmesk')||ordered(doc.phases).find(enabled)||doc.phases[0];
  if(!p.enabled)showInactive=true;
  openSet=new Set([p.id]);pick=byTime(p).find(enabled)?.id||p.id;panel=true;
  render();window.scrollTo(0,0);
}
function importFile(){
  const f=$('#file');f.value='';dismiss();f.click();
}
$('#file').addEventListener('change',async e=>{
  const f=e.target.files?.[0];if(!f)return;
  try{
    if(/\.zip$/i.test(f.name)){
      await mediaIO.send(f,'bundle.zip');
      const data=await rpc('imports');
      const draft={key:'draft',name:uniqueName(stem(data.file)),doc:checkDoc(data.plan)};
      unsafeSwitch(()=>load(draft));return;
    }
    if(f.size>5242880)throw Error('Velg en fil på maks 5 MiB.');
    const input=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());
    const plan=readJSON(input);
    if(docFiles(plan).length)throw Error("Templaten har vedlegg. Importer den komplette ZIP-filen.");
    const draft={key:'draft',name:uniqueName(f.name.replace(/\.json$/i,'').trim().slice(0,120)||'Importert template'),doc:plan,rev:0,ts:0};
    unsafeSwitch(()=>{load(draft);if(diffTimes().length)showCalculation();else toast('Importert som kladd. Ingen lagrede templater er erstattet.')});
  }catch(ex){dialog('Kunne ikke importere','<p>'+esc(ex.message)+'</p><p>Den åpne templaten er uendret.</p>')}
});
function exportFile(){
  if(problems.some(w=>!w.warn))return problemsView();
  const url=URL.createObjectURL(new Blob([serial(wirePlan(),null,2)+'\n'],{type:'application/json'}));
  const a=document.createElement('a');a.download=(name.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-').trim()||'Brewday')+'.json';
  a.href=url;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
  toast('JSON-fil opprettet. Biblioteket er uendret.');
}
// Row operations use stable IDs. A move changes only a point's phase prefix and any links to it.
function fillPhase(source){
  const slot=nextPhase(doc);
  if(!slot)return dialog('Ingen ledig faseplass','<p>Skjema 1.0 støtter 15 faser. Fjern en ubrukt fase eller aktiver en eksisterende.</p>');
  const id=slot.id,order=slot.order_id;checkpoint();
  if(source){
    Object.assign(slot,copy(source),{id,order_id:order,title:(source.title||'Fase').slice(0,112)+' – kopi'});
    for(const i of slot.items)i.id=id+i.id.slice(2);
  }else Object.assign(slot,{enabled:true,title:'Ny fase',duration_min:0});
  const active=ordered(doc.phases).filter(p=>p.enabled&&p.id!==id);
  const pos=source||active.find(p=>p.duration_min===0&&p===active.at(-1));
  if(pos)doc.phases=reorder(doc.phases,id,ordered(doc.phases).filter(p=>p.id!==id).indexOf(pos)+(source?1:0));
  select(id,{reveal:true,expand:true,focus:'title'});
}
function fillTimer(source){
  const slot=nextTimer(doc);
  if(!slot)return dialog('Ingen ledig timerplass','<p>Skjema 1.0 støtter opptil 15 timere.</p>');
  const {id,order_id}=slot;checkpoint();
  if(!doc.timers.includes(slot))doc.timers.push(slot);
  if(source)Object.assign(slot,copy(source),{id,order_id,text:(source.text||'Timer').slice(0,112)+' – kopi'});
  else Object.assign(slot,{enabled:true,text:'Ny timer'});
  select(id,{reveal:true,focus:'text'});
}
function fillItem(p,last=false){
  const free=nextPoint(p,doc);
  if(!free)return dialog('Ingen ledig plass','<p>Det er plass til 15 fasepunkter per fase, inkludert inaktive. Kontroller også timerkoblingene.</p>');
  checkpoint();
  const item={...newItem(),...free};
  if(last){
    item.name='Slutt på '+label(p);
    item.time.offset_min=p.duration_min;
    item.type='control';
  }
  p.items.push(item);
  select(free.id,{reveal:true,focus:last?'time.offset_min':'name'});
}
function transfer(i,moving){
  const from=find(doc,head(i.id)),refs=links(doc,i.id);
  const toList=ordered(doc.phases).filter(p=>p.enabled&&(!moving||p!==from)&&nextPoint(p,doc));
  if(!toList.length)return dialog('Ingen ledig plass','<p>Ingen aktuelle faser med ledige punktplasser. Aktiver en fase eller frigjør plass.</p>');
  const first=toList.includes(from)?from:toList[0],verb=moving?'Flytt':'Kopier';
  dialog(verb+' fasepunkt','<p><b>'+esc(label(i))+'</b> · '+esc(from.title)+'</p><label class="field">Til fase<select id="dest">'+toList.map(p=>'<option value="'+p.id+'" '+(p===first?'selected':'')+'>'+esc(numberOf(p)+' · '+label(p))+'</option>').join('')+
  '</select></label><div id="preview"></div>',verb,(v,check)=>{
    if(check)return;
    const to=find(doc,v.dest),free=nextPoint(to,doc);
    const dest={...copy(i),...free};checkpoint();
    if(moving){
      from.items=from.items.filter(x=>x!==i);
      for(const l of refs)l.t[l.side].ref_id=free.id;
    }else dest.name=(dest.name||'Punkt').slice(0,246)+' – kopi';
    to.items.push(dest);if(!dest.enabled)showInactive=true;
    select(dest.id,{reveal:true,focus:'name'});toast(moving?'Fasepunkt flyttet.':'Kopi opprettet.');
  });
  function update(){
    const to=find(doc,$('#dest').value),free=nextPoint(to,doc);
    const duration=basis({...to,items:[...to.items,i]}).mins;
    const m=due({...to,duration_min:duration},i);
    const removed=basis({...from,items:from.items.filter(other=>other!==i)}).mins;
    $('#preview').innerHTML=`<div class="hintbox">${i.id} → ${free.id} · ${due(from,i)} → ${m} min fra fasestart<br>${REFS[i.time.reference]} ${offset(i.time.offset_min)} min beholdes.<br>${esc(label(to))} · ${to.duration_min} → ${duration} min${moving&&from.enabled?'<br>'+esc(label(from))+' · '+from.duration_min+' → '+removed+' min':''}</div>`+
    (m>duration||m<0?'<div class="alertbox">Punktet havner utenfor planlagt fasetid.</div>':'')+
    (refs.length?moving?'<p>Disse koblingene følger med fra '+i.id+' til '+free.id+'</p>'+refs.map(l=>'<div class="hintbox">'+esc(label(l.t))+' · '+(l.side==='start'?'start':'slutt')+'</div>').join(''):'<p>Timerne beholder koblingen til originalen.</p>':'');
  }
  $('#dest').onchange=update;update();
}
function removeRow(id){
  const r=find(doc,id),k=kind(id),refs=links(doc,id);
  if(refs.length)return dialog('Koblet til timer','<p>Velg en ny referanse i disse timerne før du sletter raden. Du kan også fjerne timeren.</p>'+refs.map(l=>btn('toTimer:'+l.t.id,'link',label(l.t)+' · '+l.ref,'textonly')).join(''));
  confirmIt('Slette «'+label(r)+'»?',k==='phase'?'<p>Dette tømmer fasen og alle '+r.items.length+' fasepunktene. Faseplassen blir ledig.</p>':'<p>Du kan bruke Angre for å hente raden tilbake.</p>','Slett',()=>{
    checkpoint();
    if(k==='point'){
      const p=find(doc,head(id));p.items=p.items.filter(x=>x!==r);pick=p.id;
    }else if(k==='phase'){
      Object.assign(r,freshPhase(id,r.order_id));doc.phases=reorder(doc.phases,id,14);openSet.delete(id);pick='doc';panel=false;
    }else{doc.timers=updateOrder(ordered(doc.timers).filter(x=>x!==r));pick='doc';panel=false}
    if(mobile.open)mobile.close();render();toast('Raden er slettet.');
  },true);
}
function adjacent(id,step){
  const a=kind(id)==='timer'?visibleT():visibleF();
  return a[a.findIndex(r=>r.id===id)+step];
}
const canStep=(id,s)=>!!adjacent(id,s);
function place(id,target){
  if(!target||id===target.id)return;
  const group=kind(id)==='timer'?'timers':'phases';
  checkpoint();doc[group]=reorder(doc[group],id,ordered(doc[group]).indexOf(target));
  render();$('#row-'+id)?.scrollIntoView({block:'nearest'});
}
let dragging='';
document.addEventListener('dragstart',e=>{
  if(!e.target.dataset.drag)return;
  dragging=e.target.dataset.drag;e.dataTransfer.setData('text/plain',dragging);e.dataTransfer.effectAllowed='move';
});
function dropClear(){for(const el of $$('.drophere'))el.classList.remove('drophere')}
document.addEventListener('dragover',e=>{
  if(!dragging)return;
  const target=e.target.closest('.phase');dropClear();
  if(target){e.preventDefault();target.classList.add('drophere')}
});
document.addEventListener('drop',e=>{
  if(!dragging)return;e.preventDefault();
  const p=e.target.closest('.phase');if(p)place(dragging,find(doc,p.id.slice(4)));
  dragging='';dropClear();
});
document.addEventListener('dragend',()=>{dragging='';dropClear()});
const menu=$('#menu');let menuY=0;
function hideMenu(){menu.hidden=true}
function showMenu(id,el){
  const k=kind(id),r=find(doc,id);
  const menuItem=(a,g,s,cls='',disabled=false)=>btn(a+':'+id,g,s,cls,s,disabled?'disabled':'');
  if(k==='doc')menu.innerHTML=menuItem('rename','edit','Nytt navn på kopi')+menuItem('reset','restore','Forkast endringer','danger',!dirty)+menuItem('sample','layers','Åpne original IPL')+menuItem('help','info','Hjelp');
  else menu.innerHTML=menuItem('select','edit','Rediger')+menuItem('copy','copy','Kopier')+
    (k==='point'?menuItem('move','switch','Flytt til annen fase'):menuItem('up','arrowup','Flytt opp','',!canStep(id,-1))+menuItem('down','arrowdown','Flytt ned','',!canStep(id,1)))+
    menuItem('toggle','settings',r.enabled?'Deaktiver':'Aktiver')+menuItem('delete','trash','Slett','danger');
  menuY=scrollY;menu.hidden=false;const b=el.getBoundingClientRect();
  menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,b.right-menu.offsetWidth))+'px';
  menu.style.top=(b.bottom+menu.offsetHeight+8<innerHeight?b.bottom+4:Math.max(8,b.top-menu.offsetHeight-4))+'px';
  menu.querySelector('button:not(:disabled)')?.focus({preventScroll:true});
}
document.addEventListener('pointerdown',e=>{if(!menu.contains(e.target))hideMenu()});
document.addEventListener('focusin',e=>{if(!menu.contains(e.target)&&!e.target.closest('[data-a^="menu:"]'))hideMenu()});
window.addEventListener('scroll',()=>{if(Math.abs(menuY-scrollY)>2)hideMenu()});window.addEventListener('resize',hideMenu);
function closePanel(){
  if(mobile.open){mobile.close();return}
  panel=false;render();
}
function action(a,id,el){
  if(busy||context.locked)return;
  hideMenu();
  if(/^p[A-Z]/.test(a)||a==="backups"||a==="recover"){
    procedureAction(a,id).catch(e=>dialog("Kunne ikke fullføre",'<p>'+esc(e.message)+'</p>'));return;
  }
  const r=id?find(doc,id):null;
  switch(a){
    case 'menu':showMenu(id,el);break;
    case 'lastPoint':fillItem(r,true);break;
    case 'increment':case 'decrement':nudge(el,a==='increment'?1:-1);break;
    case 'calculation':showCalculation();break;
    case 'openPhase':dismiss();select(id,{expand:true,reveal:true});break;
    case 'scope':setScope(r,el.dataset.side,el.dataset.scope);break;
    case 'eventHelp':eventHelp();break;
    case 'foldTimer':{
      const wasOpen=pick===id&&panel;
      pick=id;panel=!wasOpen;render();
      if(!wasOpen)$('#row-'+id)?.scrollIntoView({block:'nearest'});
      break;
    }
    case 'dismiss':dismiss();break;
    case 'ok':accept();break;
    case 'help':help();break;
    case 'theme':dark=!dark;navbar();break;
    case 'tab':
      if(tab===id)return;
      tab=id;
      if(tab==='note'){panel=false;pick='doc'}
      else if(tab==='timers'){pick=ordered(doc.timers).find(enabled)?.id||'doc';panel=pick!=='doc'}
      else{const p=ordered(doc.phases).find(p=>p.enabled&&openSet.has(p.id))||ordered(doc.phases).find(enabled);pick=(p&&openSet.has(p.id)&&byTime(p).find(enabled)?.id)||p?.id||'doc';panel=pick!=='doc'}
      render();break;
    case 'fold':
      if(openSet.has(id)){openSet.delete(id);if(head(pick)===id){pick=id;panel=false}}
      else{openSet.add(id);pick=id;panel=true}
      render();break;
    case 'expand':
      if(visibleF().every(p=>openSet.has(p.id))){openSet.clear();panel=false;pick='doc'}else visibleF().forEach(p=>openSet.add(p.id));
      render();break;
    case 'inactive':showInactive=true;render();break;
    case 'select':select(id);break;
    case 'jump':select(id,{expand:true,reveal:true,noPanel:true});break;
    case 'links':dialog('Tilknyttede timere',links(doc,id).map(l=>btn('toTimer:'+l.t.id,'link',label(l.t)+' · '+(l.side==='start'?'start':'slutt'),'textonly')).join(''));break;
    case 'toTimer':dismiss();select(id,{reveal:true});break;
    case 'time':select(id,{focus:'time.offset_min'});break;
    case 'closepanel':closePanel();break;
    case 'problems':problemsView();break;
    case 'issue':goProblem(+id);break;
    case 'addPhase':fillPhase();break;
    case 'addTimer':fillTimer();break;
    case 'addPoint':fillItem(r);break;
    case 'copy':if(kind(id)==='point')transfer(r,false);else if(kind(id)==='phase')fillPhase(r);else fillTimer(r);break;
    case 'move':transfer(r,true);break;
    case 'delete':removeRow(id);break;
    case 'toggle':
      checkpoint();r.enabled=!r.enabled;
      if(!r.enabled&&((pick===id||head(pick)===id)||links(doc,id).length))showInactive=true;
      render();break;
    case 'up':case 'down':place(id,adjacent(id,a==='up'?-1:1));break;
    case 'undo':case 'redo':historyStep(a==='undo');break;
    case 'library':library();break;
    case 'reset':discard();break;
    case 'new':unsafeSwitch(()=>askName('Ny template',uniqueName('Ny template'),'Opprett',s=>load({key:'draft',rev:0,ts:0,name:s,doc:freshPlan()})));break;
    case 'sample':sampleCopy();break;
    case 'load':unsafeSwitch(()=>task(()=>openFile(files[+id])));break;
    case 'remove':removeEntry(+id);break;
    case 'rename':askName('Nytt navn på kopi',name,'Bruk navn',s=>{if(s!==name){checkpoint();name=s;render()}},base.key);break;
    case 'save':case 'saveAs':save(a==='saveAs');break;
    case 'import':importFile();break;
    case 'export':exportChoice();break;
    case 'json':dismiss();exportFile();break;
    case 'zip':dismiss();task(async()=>mediaIO.save(await mediaIO.get({source:'export',name:base.key,rev:base.rev}),stem(base.key)+'.zip'));break;
  }
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-a]');
  if(b){const [a,id]=b.dataset.a.split(':');action(a,id,b);return}
  const row=e.target.closest('[data-select]');
  if(row&&!e.target.closest('button,input,select,label,textarea'))select(row.dataset.select);
});
document.addEventListener('keydown',e=>{
  if(busy||context.locked||!ready)return;
  if(modal.open){
    if(e.key==='Enter'&&e.target.tagName==='INPUT'&&onSubmit){e.preventDefault();accept()}
    return;
  }
  if(e.key==='Escape'){
    if(!menu.hidden){hideMenu();return}
    if(!mobile.open&&panel&&tab!=='note'&&!e.target.closest('select'))closePanel();return;
  }
  if((e.ctrlKey||e.metaKey)&&!e.altKey){
    const key=e.key.toLowerCase();
    if(['z','y','s'].includes(key)){
      e.preventDefault();if(key==='s')save(e.shiftKey);else historyStep(key==='z'&&!e.shiftKey);
    }
  }else if(e.key==='Enter'&&e.target.tagName==='INPUT'&&e.target.dataset.key)e.target.blur();
});
$('#retry').onclick=()=>boot(initialDraft);

function procedureForm(r){
 const p=r.procedure;
 const bar=`<div class="pbar"><h3>${icon('list')} Prosedyre og vedlegg</h3>${p?btn('pPreview','note','Forhåndsvis','outline'):btn('pAdd','add','Legg til prosedyre','outline')}</div>`;
 if(!p)return `<div class="pcard">${bar}</div>`;
 const files=p.attachments.map((n,i)=>`<div class="pfile">${btn("pFile:"+i,"note",n,"plain")}${btn("pRemove:"+i,"close","","dim","Koble fra fil")}</div>`).join("");
 return `<div class="pcard">${bar}
 <label class="field">Overskrift<input data-p="title" value="${esc(p.title)}"></label>
 <div class="pbar"><b>Fremgangsmåte</b>${btn('pStep','add','Nytt trinn','textonly')}</div>
 ${p.steps.map((s,i)=>`<div class="pstep"><b>${i+1}</b><textarea rows="1" aria-label="Trinn ${i+1}" data-p="${i}" placeholder="Beskriv handlingen">${esc(s)}</textarea>${btn('pUp:'+i,'arrowup','','dim','Flytt opp',!i?'disabled':'')}${btn('pDown:'+i,'arrowdown','','dim','Flytt ned',i===p.steps.length-1?'disabled':'')}${btn('pDelete:'+i,'trash','','dim','Fjern trinn')}</div>`).join('')}
 <div class="pbar"><b>Vedlegg · ${p.attachments.length}</b><div>${btn('pChoose','box','Hent fra template eller sesjon','textonly')}${btn('pUpload','upload','Velg filer','outline')}</div></div>
 <div class="pfiles">${files||'<small>Bilde, PDF eller video</small>'}</div>
 <div class="pbar">${btn('pClear','trash','Fjern prosedyre','danger textonly')}</div></div>`;
}

// Procedure editing. Browser drafts keep file references and server-verified checksums.
let libraryItems=[],restoreList=[];
const docFiles=plan=>[...new Set(plan.phases.flatMap(p=>[p,...p.items]).flatMap(r=>r.procedure?.attachments||[]))];
function wirePlan(){
 const out=copy(doc);
 out.schema_version="2.0";
 out.files=Object.fromEntries(docFiles(doc).map(n=>[n,doc.files?.[n]]));
 return out;
}
function checkDoc(d, draft=false){
 if(d?.schema_version==="1.0"&&!draft)return checkStructure(d);
 const stripped=copy(d), files=stripped.files||{},used=new Set();
 if(!draft && (d.schema_version!=="2.0"||!d.files||Array.isArray(d.files)))throw Error("Ukjent format");
 delete stripped.files;
 stripped.schema_version="1.0";
 for(const ph of stripped.phases)for(const row of [ph,...ph.items]){
  if(!Object.hasOwn(row,"procedure"))continue;
  const p=row.procedure;
  if(!p||Object.keys(p).sort().join()!=="attachments,steps,title"||typeof p.title!=="string"||
    !Array.isArray(p.steps)||!p.steps.every(t=>typeof t==="string")||!Array.isArray(p.attachments)||
    (!draft&&(!p.title.trim()||p.steps.some(t=>!t.trim())||!p.steps.length&&!p.attachments.length)))
    throw Error("Ugyldig prosedyre");
  for(const n of p.attachments){
   if(typeof n!=="string"||!Object.hasOwn(files,n)||!/^[a-f0-9]{64}$/.test(files[n]))throw Error("Mangler fil eller kontrollsum");
   used.add(n);
  }
  delete row.procedure;
 }
 if(!draft&&used.size!==Object.keys(files).length)throw Error("Vedlegg uten referanse");
 checkStructure(stripped);
 return d;
}
function validProcedures(){
 const row=doc.phases.flatMap(p=>[p,...p.items]).find(({procedure:p})=>p&&
  (!p.title.trim()||p.steps.some(x=>!x.trim())||!p.steps.length&&!p.attachments.length));
 if(!row)return true;
 select(row.id,{reveal:true});toast("Sjekk overskrift og trinn. Legg inn minst ett trinn eller vedlegg.");return false;
}
function redrawForm(){editKey="";render()}
async function attach(file,r){
 let n=file.name;
 if(doc.files?.[n]||docFiles(doc).includes(n)){
  const dot=n.lastIndexOf(".");
  for(let i=2;doc.files?.[n];i++)n=file.name.slice(0,dot)+"-"+i+file.name.slice(dot);
 }
 await mediaIO.send(file,n);
 const data=await rpc("digest",{name:n});
 checkpoint();
 doc.schema_version="2.0";doc.files??={};doc.files[n]=data.digest;
 r.procedure.attachments.push(n);
 redrawForm();
}
async function openAttachment(n){
 const source=base.doc.files?.[n]===doc.files[n]&&base.rev?"template":"draft";
 return mediaIO.show(await mediaIO.get({source,template:base.key,rev:base.rev,name:n}));
}
async function procedureAction(a,id){
 const r=find(doc,pick),p=r?.procedure,i=Number(id);
 if(a==="backups"){
  restoreList=(await rpc("library")).backups;
  return dialog("Sikkerhetskopier",restoreList.map((n,j)=>`<div class="pbar"><span>${esc(n)}</span>${btn("recover:"+j,"restore","Åpne kopi","outline")}</div>`).join("")||"<p>Ingen kopier ennå.</p>");
 }
 if(a==="recover")return unsafeSwitch(()=>task(async()=>{
   const data=await rpc("imports",{backup:restoreList[i]});
   load({key:"draft",name:uniqueName(stem(data.file)),doc:checkDoc(data.plan)});
   toast("Åpnet som egen kladd. Lagre når du er klar.");
 }));
 if(a==="pAdd"){checkpoint();r.procedure={title:r.title||r.name||"Prosedyre",steps:[],attachments:[]};doc.schema_version="2.0";doc.files??={};redrawForm();return}
 if(!p)return;
 if(a==="pPreview")return dialog(p.title,"<ol>"+p.steps.map(t=>"<li>"+esc(t)+"</li>").join("")+"</ol>"+p.attachments.map((n,j)=>btn("pFile:"+j,"note",n,"outline")).join(""));
 if(a==="pFile")return openAttachment(p.attachments[i]);
 if(a==="pClear")return confirmIt("Fjern prosedyren?","<p>Andre prosedyrer beholdes.</p>","Fjern",()=>{checkpoint();delete r.procedure;redrawForm()},true);
 if(a==="pUpload"){const el=$("#pInput");el.value="";el.click();return}
 if(a==="pChoose"){
  const saved=await rpc("library");
  const current=docFiles(doc).filter(n=>!p.attachments.includes(n)).map(name=>({name}));
  libraryItems=current.concat(saved.entries);
  return dialog("Hent vedlegg",libraryItems.map((f,j)=>`<div class="pbar"><span>${esc(f.name)}<small>${esc(f.sid||"Denne templaten")} ${esc(f.caption)}</small></span>${btn("pLink:"+j,"add",f.sid?"Kopier inn":"Koble til","outline")}</div>`).join("")||"<p>Fant ingen vedlegg.</p>");
 }
 if(a==="pLink"){
  const item=libraryItems[i];dismiss();
  if(item.sid)return task(async()=>attach(await mediaIO.get(item),r));
  checkpoint();p.attachments.push(item.name);
 }else{
  checkpoint();
  if(a==="pStep")p.steps.push("");
  if(a==="pUp"||a==="pDown"){
   const j=i+(a==="pUp"?-1:1);
   [p.steps[i],p.steps[j]]=[p.steps[j],p.steps[i]];
  }
  if(a==="pDelete")p.steps.splice(i,1);
  if(a==="pRemove")p.attachments.splice(i,1);
 }
 redrawForm();
 if(a==="pStep")$$("[data-p]").at(-1).focus();
}
document.addEventListener("input",e=>{
 const k=e.target.dataset.p;
 if(k===undefined||busy||context.locked)return;
 checkpoint("proc"+pick+k);
 const p=find(doc,pick).procedure;
 if(k==="title")p.title=e.target.value;else p.steps[Number(k)]=e.target.value;
 dirty=serial(doc)!==serial(base.doc)||base.name!==name||base.key==="draft";stats();
});
$("#pInput").onchange=e=>{
 const row=find(doc,pick),items=[...e.target.files];
 task(async()=>{for(const file of items)await attach(file,row)});
};
function exportChoice(){
 if(!validProcedures())return;
 const saved=base.rev&&!dirty;
 dialog("Eksporter template",`<p>ZIP inneholder den lagrede templaten med alle vedlegg. JSON inneholder bare henvisninger til filene.</p>${saved?btn("zip","download","Last ned komplett ZIP","primary"):"<p>Lagre først for å hente komplett ZIP.</p>"}${btn("json","download","Last ned JSON","outline")}`);
}
