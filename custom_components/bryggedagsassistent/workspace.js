'use strict';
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
icons.stop='M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M9 9h6v6H9z';
const icon=(name,size=17)=>name?`<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${['more','grip'].includes(name)?3.5:1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`:'';
const btn=(a,g,text='',cls='',title=text,extra='')=>`<button type="button" data-a="${a}" class="${cls} ${text?'':'square'}" title="${esc(title)}" aria-label="${esc(title)}" ${extra}>${icon(g)}${text?'<span>'+esc(text)+'</span>':''}</button>`;

Object.assign(icons,{
 shield:'M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6',refresh:'M20 9a8.5 8.5 0 1 0-1 8M20 3v6h-6',
 disk:'M2 14h20v6H2z M2 14l4-10h12l4 10M6 17h.2m3 0h.2', search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0m-2 6 6 6',
 image:'M3 3h18v18H3z M3 17l5-6 4 5 3-3 6 6M17 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',video:'M2 6h13v12H2zM15 10l7-4v12l-7-4',
 play:'M6 3l14 9-14 9z',pause:'M7 4v16m10-16v16M9 4v16m6-16v16',next:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9l4 3-4 3zM16 9v6',
 back:'M21 12H3m8-8-8 8 8 8',mark:'M21 11v9H3V3h12M8 10l4 4L22 3',
 brew:'M4 6h14v11q0 4-4 4H8q-4 0-4-4V6ZM18 8h2q5 4 0 8h-2M8 2v1m4-1v1M4 11h14',
 wrench:'M20 4l-4 4-3-3 3-3a6 6 0 0 0-8 8L2 17l5 5 7-8a6 6 0 0 0 6-10Z',
 paper:'M6 2h8l5 5v15H5V2zM14 2v6h5M8 12h8m-8 4h6',
 activity:'M2 12h5l3-9 4 18 3-9h5',camera:'M2 7h5l2-3h6l2 3h5v13H2zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0'
});
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s)), main=$('main'),modal=$('#modal'),viewer=$('#viewer');
const badge=(text,cls='',sym='')=>`<span class="pill ${cls}">${icon(sym,14)}${esc(text)}</span>`,tile=(i,c='')=>`<span class="icon ${c}">${icon(i,23)}</span>`;
const cut=(name,text)=>`<div><h4>${esc(name)}</h4><p>${esc(text)}</p></div>`;
const msg=(title,body,color='')=>`<div class="message ${color}">${cut(title,body)}</div>`;
const lead=(title,sub,buttons)=>`<div class="split lead"><div><h1>${title}</h1><p>${sub}</p></div><div class="row">${buttons}</div></div>`;
const pad=n=>String(n).padStart(2,'0'), clock=()=>new Date().toLocaleTimeString('nb-NO',{hour12:false}).replaceAll('.',':');
let page=2,dark=matchMedia("(prefers-color-scheme:dark)").matches,tm;
function toast(s){clearTimeout(tm);$('#toast').textContent=s;tm=setTimeout(()=>$('#toast').textContent='',4300)}
function popup(title,body,size='',el=modal){
 el.className=size;el.innerHTML=`<div class="head split"><h2>${esc(title)}</h2>${btn('close','close','','plain','Lukk')}</div><div class="pad stack">${body}</div>`;
 if(!el.open)el.showModal();el.scrollTop=0;
}
for(let d of [modal,viewer])d.addEventListener('close',()=>{if(!d.open)d.innerHTML=''});
const types={activity:'Aktivitet',control:'Kontroll',addition:'Tilsetning',measurement:'Måling',warning:'Varsel'};
const sorted=a=>a.filter(x=>x.enabled).sort((x,y)=>x.order_id-y.order_id);
const due=(p,i)=>60*(i.time.offset_min+(i.time.reference==='phase_end'?p.duration_min:0));
const pt=p=>sorted(p.items).sort((x,y)=>due(p,x)-due(p,y));
const len=p=>p.duration_min*60;
const duration=v=>(v<0?'-':'')+(Math.abs(v)>=3600?Math.floor(Math.abs(v)/3600)+'t '+pad(Math.floor(Math.abs(v)/60)%60)+'m':Math.floor(Math.abs(v)/60)+':'+pad(Math.abs(v)%60));
const targetName=id=>phases.flatMap(p=>[p,...pt(p)]).find(x=>x.id===id);
const nameOf=id=>targetName(id)?.name||targetName(id)?.title||'Hele bryggedagen';
// The elapsed times are always in seconds. A finished attempt is never projected again.
let finishedSpans=[], planAnchor=null, planPick=null;
function projectSchedule(start, closed, all, pos, tries, wall, spent){
 const rows=[];
 let last=start;
 const place=(i,n,end,state)=>{
  const p=all[i];
  rows.push({p,i,attempt:n,start:last,end,state});
  last=end;
 };
 for(const item of closed)place(item.i,item.attempt,start+1000*item.end,'done');
 const now=start+1000*wall;
 place(pos,tries[pos],now+1000*Math.max(0,60*all[pos].duration_min-spent),'active');
 for(let i=pos+1;i<all.length;i++)place(i,tries[i]+1,last+60000*all[i].duration_min,'later');
 return {start,now,end:last,rows,active:closed.length};
}
function timelineControl(){
 return `<section id="phaseplan" aria-label="Tidslinje for bryggedagen" class="card">
 <div class="pp-summary"><h2>Tidslinje</h2><div class="pp-overview" id="ppinfo"></div>
 <div class="pp-tools">
 ${phase().procedure?`<button class="mini pp-procedure soft" data-a="docs:${phase().id}" aria-label="Faseprosedyre for ${esc(phase().title)}" title="Faseprosedyre for ${esc(phase().title)}" aria-haspopup="dialog">${icon('paper',16)}<span class="regularLabel">Faseprosedyre</span><span class="briefLabel">Prosedyre</span></button>`:''}
 <button class="mini pp-open" data-a="allphases" aria-haspopup="dialog">${icon('list',16)}<span class="regularLabel">Alle fasetider</span><span class="briefLabel">Alle tider</span></button></div></div>
 <div class="pp-rail" id="pprail"><div class="pp-bars"></div><div class="pp-ticks"></div><i class="pp-pin" aria-hidden="true"></i></div>
 </section>`;
}
function tabLabel(r){
 return r.p.title+(r.attempt>1?' · forsøk '+r.attempt:'');
}
function ppStatus(r){
 return r.state==='done'?'Gjennomført':r.state==='active'?(paused?'Pause':'Pågår'):'Planlagt';
}
function ppTicks(s,w){
 const span=s.end-s.start;
 const startTxt=scheduleTime(s.start,s.start), endTxt=scheduleTime(s.end,s.start);
 if(span<=0)return `<b class="pp-left">Start ${startTxt}</b><b class="pp-right">Ferdig ${endTxt}</b>`;
 const clockPos=(s.now-s.start)*w/span;
 const tight=w<530;
 const lo=tight?44:75,hi=w-(tight?49:79)-(endTxt.length>5?15:0);
 const stamp=scheduleTime(s.now,s.start),half=stamp.length>5?46:37;
 const mid=Math.max(lo+half,Math.min(hi-half,clockPos));
 let out=`<b class="pp-left">${tight?'':'Start '}${startTxt}</b><b class="pp-right">${tight?'':'Slutt ca. '}${endTxt}</b>`;
 const step=([1,2,5,10,15,30,60,120,180,240,360,720,1440,2880,5760,11520].find(n=>n*60000*w/span>=(tight?50:78))||23040)*60000;
 const zone=zoneOffset(s.start);
 const first=Math.ceil((s.start-zone)/step)*step+zone;
 for(let at=first;at<s.end;at+=step){
   const x=(at-s.start)*w/span, txt=scheduleTime(at,s.start);
   const d=txt.length>5?29:20;
   if(x<lo+d||x>hi-d||Math.abs(mid-x)<half+d+9)continue;
   out+=`<span class="pp-tick" style="left:${x}px">${txt}</span>`;
 }
 const pos=span>0?clockPos:0;
 if(Math.abs(pos-mid)>7)out+=`<i class="pp-leader" style="left:${Math.min(mid,pos)}px;width:${Math.abs(mid-pos)}px"></i>`;
 return out+`<b class="pp-now" style="left:${mid}px">Nå ${stamp}</b>`;
}
function ppInfo(s){
 const active=s.rows[s.active],next=s.rows[s.active+1];
 const time=t=>scheduleTime(t,s.start);
 const state=paused?'Pause':s.now>active.start&&s.now>=active.end?'Venter på fasebytte':'';
 return `<span class="pp-name"><i></i>${esc(tabLabel(active))}</span><span class="pp-hours">${time(active.start)}–${time(active.end)}</span>${state?`<span class="pp-state">${state}</span>`:''}${next?`<span class="pp-follow">${icon('right',14)}<span>Neste <strong>${esc(next.p.title)}</strong> kl. ${time(next.start)}</span></span>`:''}`;
}
function drawSchedule(s){
 const el=$('#phaseplan');if(!el)return;
 const rail=el.querySelector('.pp-rail'),w=rail.clientWidth;
 if(!w)return;
 const span=s.end-s.start,frac=t=>span>0?100*(t-s.start)/span:0;
 rail.style.setProperty('--position',frac(s.now)+'%');
 const details=ppInfo(s);
 if(el.dataset.info!==details){$('#ppinfo').innerHTML=details;el.dataset.info=details}
 const ts=[s.start,s.end,w,paused].join('-');
 if(el.dataset.ts!==ts){
   el.dataset.ts=ts;
   const boxes=rail.querySelector('.pp-bars');
   const bars=s.rows.map((r,k)=>{
    const duration=r.end-r.start;
    if(duration<=0)return '';
    const dx=100*duration/span,px=w*duration/span;
    const label=r.p.title.split(/ (?:av|og|til|i) /)[0];
    const text=px>Math.max(32,9+label.length*6.9)?label:px>=22?pad(r.i+1):'';
    const gap=Math.min(3,px*.14);
    const title=pad(r.i+1)+' · '+tabLabel(r)+' · '+scheduleTime(r.start,s.start)+'–'+scheduleTime(r.end,s.start)+' · '+ppStatus(r);
    const edge=k===s.active?' pp-active':'';
    return `<button class="pp-chunk pp-${r.i%12}${edge}" data-a="showphase:${k}" aria-haspopup="dialog" aria-label="${esc(title)}" title="${esc(title)}" style="left:${frac(r.start)}%;width:calc(${dx}% - ${gap}px)"><span>${esc(text)}</span></button>`;
   }).join('');
   if(boxes.dataset.content!==bars){
    const focus=boxes.contains(document.activeElement)?document.activeElement.dataset.a:null;
    boxes.innerHTML=bars||'<small>Ingen planlagte minutter</small>';
    boxes.dataset.content=bars;
    if(focus)boxes.querySelector('[data-a="'+focus+'"]')?.focus({preventScroll:true});
   }
 }
 const marker=rail.querySelector('.pp-pin');
 const markerX=frac(s.now)*w/100;
 const button=rail.querySelector('.pp-active');
 if(button){
  const text=button.querySelector('span');
  marker.classList.toggle('splitline',!!text.textContent&&Math.abs(markerX-button.offsetLeft-button.offsetWidth/2)<text.offsetWidth/2+3);
 }
 const lane=rail.querySelector('.pp-ticks'),ticks=ppTicks(s,w);
 if(lane.dataset.mark!==ticks){lane.innerHTML=ticks;lane.dataset.mark=ticks}
 if(modal.open&&$('#ppTimes'))updatePhaseList(s);
}
function phaseList(selected){
 const s=brewSchedule(calc());
 planPick=selected;
 popup('Alle fasetider','<div id="ppTimes"></div>','wide');
 updatePhaseList(s);
 if(selected!=null)$('#ppTimes .picked')?.scrollIntoView({block:'nearest'});
}
function updatePhaseList(s){
 const host=$('#ppTimes');if(!host)return;
 const key=[Math.floor(s.now/60000),Math.floor(s.end/60000),paused,planPick].join('/');
 if(host.dataset.key===key)return;host.dataset.key=key;
 const dayOffset=dateIndex(s.end)-dateIndex(s.start);
 const dayNote=dayOffset?' +1 betyr neste dag.':'';
 const fmt=t=>scheduleTime(t,s.start);
 const rows=s.rows.map((r,k)=>{
  const n=Math.round((r.end-r.start)/60000);
  const value=r.end===r.start?'0 min':n===0?'<1 min':n+' min';
  return `<tr class="${r.state} ${k===planPick?'picked':''}"><th scope="row"><span class="pp-dot pp-${r.i%12}">${pad(r.i+1)}</span><span>${esc(tabLabel(r))}<small>${ppStatus(r)}</small></span></th><td>${fmt(r.start)}</td><td>${fmt(r.end)}</td><td>${esc(value)}</td><td>${ppStatus(r)}</td></tr>`;
 }).join('');
 host.innerHTML=`<div class="pp-totals"><span>Start <b>${fmt(s.start)}</b></span><span>Nå <b>${fmt(s.now)}</b></span><span>Estimert ferdig <b>${fmt(s.end)}</b></span></div>
 <table aria-label="Start og slutt for hver fase"><thead><tr><th>Fase</th><th>Start</th><th>Slutt</th><th>Varighet</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>
 <p>Gjennomførte faser har faktiske tider. Slutten av aktiv fase og kommende tider er estimater.${dayNote}${paused?' Beregningen forutsetter at du fortsetter nå.':''}</p>`;
}
const symbol=(shape,c,title='')=>`<span role="img" aria-label="${esc(title)}" title="${esc(title)}" class="marker ${shape?'sq':'round'} ${c}"></span>`;
const miniDoc=(r,t='Vis prosedyre')=>r?.procedure?btn('docs:'+r.id,'paper',t,'mini soft'):'';
function timeline(m){
 const n=m.p.duration_min,total=Math.min(14400,n+m.o);
 const cells=Array.from({length:total},(_,k)=>`<i class="${k>=n?'extra':k<m.mins?'spent':'plan'}"></i>`);
 const rows=[];for(let i=0;i<cells.length;i+=15)rows.push('<div class="mins">'+cells.slice(i,i+15).join('')+'</div>');
 const progress=n?Math.round(100*m.t/(60*n)):0;
 const remainMinutes=Math.ceil(m.rest/60);
 return `<div class="measureTop">
 <div class="currentPhase"><span>Aktiv fase</span><strong>${esc(m.p.title)}</strong></div>
 <div class="currentShare"><span>Fremdrift aktiv fase</span><strong>${progress} %</strong></div></div>
 <div class="elapsedCells"><div class="minutes" role="img" aria-label="${Math.min(n,m.mins)} brukt, ${Math.max(0,n-m.mins)} igjen, ${m.o} overtid">${rows.join('')}</div>
 <em>${Math.min(n,m.mins)} av ${n} min${m.o?' + '+m.o+' min overtid':''}</em></div>
 <div class="measureTimes"><span>Tid brukt <b>${m.mins} min</b></span><span>Tid igjen <b>${remainMinutes} min</b></span><span class="${m.o?'inOvertime':''}">Overtid <b>${m.o} min</b></span></div>`;
}
function nextPoint(m){
 const r=m.next;if(!r)return '<em>Ingen kommende fasepunkter.</em>';
 const delta=due(m.p,r)-m.t,late=delta<=0,manual=r.requires_confirmation;
 const title=late?(manual?'Bekreftelsespunkt oversittet':'Fasepunkt oversittet'):(manual?'Neste bekreftelsespunkt':'Neste fasepunkt');
 return `<div class="clock">${symbol(manual,late?'red':'blue',title)} ${duration(delta)}</div><strong>${title.replace('elsespunkt','elses&shy;punkt')}</strong><span>${esc(r.name)}</span>`
}
function pointLines(m){
 return m.items.map(r=>{
 const manual=r.requires_confirmation,delta=due(m.p,r)-m.t;
 const finished=m.done(r),next=m.next===r,overdue=delta<=0;
 const marker=finished&&manual?'<span class="checked" role="img" aria-label="Bekreftet">✓</span>':symbol(manual,finished?'green':next?'blue':'white',finished?'Passert':(next?'Neste ':'Kommende ')+(manual?'bekreftelsespunkt':'fasepunkt'));
 return `<div class="linePt">${marker} ${r.time.offset_min} min fra ${r.time.reference==='phase_end'?'faseslutt':'fasestart'}: [${types[r.type]}] <strong>${esc(r.name)}</strong>${r.description?' ('+esc(r.description)+')':''}${r.expected_value?' – '+esc(r.expected_value):''}${manual?' – bekreftes':''} – ${finished?(manual?'bekreftet':'passert'):(overdue?'venter ':'om ')+duration(delta)} ${r.procedure?`<button class="doclink" data-a="docs:${r.id}" aria-label="Prosedyre for ${esc(r.name)}">${icon('paper',14)} Prosedyre</button>`:''}</div>`
 }).join('')||'<em>Ingen fasepunkter i denne fasen.</em>'
}
function summaryNote(){return receipt?`<b>Tid:</b> ${receipt.at}<br><b>Fase:</b> ${esc(receipt.phase)}<br><b>Fasepunkt:</b> ${esc(receipt.point)}<br><b>Kommentar:</b> ${esc(receipt.text)}`:'<em>Ingen fasepunktkommentar er lagret i denne bryggedagen.</em>'}
const stateWords={running:'Pågår',paused:'På pause',waiting_event:'Venter på bekreftelse',waiting_confirmation:'Venter på fasebytte'};
function showControlState(m){
 const current=$('#status');
 const text=stateWords[m.status]||m.status,action=paused?'Fortsett':'Pause';
 if(current.dataset.state!==m.status){
  current.textContent=text;current.dataset.state=m.status;
  current.parentElement.title=action+' · '+text+' ('+m.status+')';
  current.parentElement.setAttribute('aria-label',action+' · Status: '+text);
 }
 const confirmButton=$('.workHead [data-a="confirm"]');
 const title=m.manual?'Bekreft fasepunkt · '+m.manual.name:'Ingen bekreftelsespunkter gjenstår';
 confirmButton.disabled=!m.manual;confirmButton.title=title;confirmButton.setAttribute('aria-label',title);
}
function brew(top){
 const m=calc();
 return top+timelineControl()+`<div class="grid brew duo">
 <section id="timeSide" aria-labelledby="timeHeading" class="stack brewSide">
 <div class="columnHeader"><h2 id="timeHeading" tabindex="-1">Tidsstyring</h2><button class="jumpSide plain mini" data-a="column:points">Fasepunkter ${icon('down',15)}</button></div>
 <div class="buttons workHead">
 ${btn('next','next','Neste fase')}${btn('prevAsk','back','Tilbake')}
 <button class="timeControl" data-a="pause">${icon(paused?'play':'pause')}<span>${paused?'Fortsett':'Pause'}</span><span id="status" role="status"></span></button>
 </div>
 <div class="sideBody">
 <section class="card pad bodyText" id="timeline" aria-label="Fremdrift i aktiv fase"></section>
 <div class="card pad bodyText stack"><div class="split"><span>${icon('timer')} &nbsp;Tid til ferdig bryggedag</span><span id="finish"></span></div><div class="split"><span>${icon('clock')} &nbsp;Estimert ferdig</span><span id="eta"></span></div></div>
 <section class="card pad bodyText"><h2>Aktive timere</h2><div id="timers"></div></section>
 <section class="card pad bodyText"><h2>Siste kommando</h2><b>Kommando:</b> ${esc(cmd.name)}<br><b>Resultat:</b> ${esc(cmd.result)+(cmd.reason?' · '+esc(cmd.reason):'')}<br><b>Tid:</b> ${esc(cmd.at)}</section>
 <section class="card pad bodyText"><h2>Siste rapport</h2>${latestReport()}</section>
 <div class="buttons reportRow">${btn('generate','paper','Generer rapport')}${btn('stopBrew','stop','Avslutt')}<span class="card slotBlank" aria-hidden="true" inert></span></div>
 <section class="card pad stack"><h3>Sesjonsdokumentasjon</h3><div class="row">${btn('observe','camera','Nytt vedlegg','mini soft')}${btn('observations','box','Vis vedlegg · '+obs.length,'mini')}</div></section>
 </div></section>
 <section id="pointsSide" aria-labelledby="pointsHeading" class="stack brewSide">
 <div class="columnHeader"><h2 id="pointsHeading" tabindex="-1">Fasepunkter</h2><button class="jumpSide plain mini" data-a="column:time">Tidsstyring ${icon('up',15)}</button></div>
 <div class="buttons workHead">
 ${btn('confirm','mark','Bekreft fasepunkt')}
 <div class="card nextCard" id="upcoming" role="group" aria-label="Neste fasepunkt"></div>
 <button data-a="note" aria-label="Lagre fasepunktkommentar" title="Lagre fasepunktkommentar">${icon('save')}<span class="regularLabel">Lagre fasepunkt&shy;kommentar</span><span class="briefLabel">Lagre kommentar</span></button>
 <span class="card slotBlank" aria-hidden="true" inert></span><span class="card slotBlank" aria-hidden="true" inert></span><span class="card slotBlank" aria-hidden="true" inert></span>
 </div>
 <div class="sideBody">
 <section class="card pad form" aria-label="Fasepunktkommentar">
 <label>Fasepunkt for kommentar<select id="target">${[['next','Neste aktuelle fasepunkt'],['prev','Forrige aktuelle fasepunkt'],...m.items.map(r=>[r.id,r.id+' · '+r.name])].map(([id,t])=>`<option value="${id}" ${target===id?'selected':''}>${esc(t)}</option>`).join('')}</select></label>
 <label>Kommentar<input id="note" value="${esc(note)}" maxlength="255" placeholder="Skriv en kommentar …" autocomplete="off"></label></section>
 <div class="card pad bodyText" id="pointList"></div>
 <div class="card pad bodyText lastComment"><h2>Sist lagret fasepunktkommentar</h2><div id="lastNote">${summaryNote()}</div></div>
 </div></section></div>`;
}
function tick(){
 if(page!==2||flow!=='run'||!$('#timeline'))return;
 const m=calc(),title=nextPoint(m);
 $('#timeline').innerHTML=timeline(m);$('#upcoming').innerHTML=title;showControlState(m);
 const list=$('#pointList'),focused=list.contains(document.activeElement)?document.activeElement.dataset.a:null;
 if(lastLabel!==m.t+'-'+manualSet.size||!list.firstChild){list.innerHTML=pointLines(m);lastLabel=m.t+'-'+manualSet.size;if(focused)list.querySelector('[data-a="'+focused+'"]')?.focus({preventScroll:true})}
 $('#timers').innerHTML=timerLines(m);
 $('#finish').textContent=duration(m.remain);const phaseTimes=brewSchedule(m);$('#eta').textContent=scheduleTime(phaseTimes.end,phaseTimes.start);drawSchedule(phaseTimes);
 if($('#docClock'))$('#docClock').textContent=(paused?'Pause · ':'Neste · ')+(m.next?duration(due(m.p,m.next)-m.t):'Ferdig');
}
function docs(k){
 const r=targetName(k),items=[phase(),...pt(phase())].filter(x=>x.procedure);
 popup('Dokumentasjon',`<div class="split">${badge(phase().title+' · forsøk '+attempts[index])}<span id="docClock" class="pill blue"></span></div><div class="row">${items.map(x=>btn('docs:'+x.id,'',nameOf(x.id),x.id===k?'mini soft':'mini')).join('')}</div>
 <div class="cut stack"><span class="cap">${k.includes('_')?'Fasepunkt':'Fase'} · ${esc(nameOf(k))}</span>${preview(r.procedure)}</div><div class="split cut">${btn('observe:'+k,'camera','Legg til vedlegg')}${btn('close','back','Til bryggedagen','primary')}</div>`,'wide');tick();
}
const yes=(title,info,act,label)=>popup(title,'<p>'+esc(info)+'</p><div class="split cut">'+btn('close','','Avbryt')+btn(act,'check',label,'primary')+'</div>');

let port,seq=0,state,phases=[],index,started,attempts=[],paused=false,obs=[],cmd,receipt,flow,
    target="next",note="",lastLabel,manualSet=new Set(),loading=false,query="",only=false,shown=[],fmt,links=[];
const openChecks=new Set(), requests=new Map(), phase=()=>phases[index];
const watchRail=new ResizeObserver(()=>{if(page===2&&flow==="run"&&$('#phaseplan'))drawSchedule(brewSchedule(calc()))});
function rpc(op,payload={}){
 return new Promise((resolve,reject)=>{
  const id=++seq;
  const timeout=setTimeout(()=>{requests.delete(id);reject(Error("Mangler svar fra HA. Kontroller status før nytt forsøk."))},30000);
  requests.set(id,{resolve,reject,timeout});
  port.postMessage({kind:"request",op,payload,id});
 });
}
function fields(t){
 return Object.fromEntries(fmt.formatToParts(t).map(r=>[r.type,r.value]));
}
function dateIndex(t){const f=fields(t);return Date.UTC(+f.year,f.month-1,+f.day)/86400000}
function localHour(t){const f=fields(t);return f.hour+":"+f.minute}
function zoneOffset(t){
 const f=fields(t);
 return Math.floor(t/60000)*60000-Date.UTC(+f.year,f.month-1,+f.day,+f.hour,+f.minute);
}
function scheduleTime(at,start){
 const n=dateIndex(at)-dateIndex(start);return localHour(at)+(n?' +'+n:'');
}
function brewSchedule(m){return projectSchedule(started,finishedSpans,phases,index,attempts,(state.now-started)/1000,state.elapsed/1000)}
function calc(){
 const p=phase(),items=pt(p),t=Math.floor(state.elapsed/1000),mins=Math.floor(t/60);
 return {p,t,items,mins,o:Math.max(0,mins-p.duration_min),rest:Math.max(0,len(p)-t),
  remain:Math.floor(state.remaining/1000),done:r=>manualSet.has(r.id),status:state.status,
  next:items.find(i=>i.id===state.next),manual:items.find(i=>i.id===state.manual)};
}
function timerLines(){
 return state.timers.map(t=>`<div>${t.status==='Aktiv'?'⏱':t.status==='Fullført'?'✅':t.status==='Over tiden'?'🟠':'⚪'} <b>${esc(t.name)}:</b> ${esc(t.display_text)}</div>`).join("")||"Ingen aktive timere";
}
function reportLink(name){
 return name?btn("report:"+state.reports.indexOf(name),"paper",name,"plain reportLink"):"<em>Ingen rapport ennå.</em>";
}
function latestReport(){
 return reportLink(state.latest);
}
const options=(names,sel)=>names.map(n=>`<option ${n===sel?"selected":""}>${esc(n)}</option>`).join("");
function historyPanel(){
 return `<section class="card stack pad"><h2>Historisk rapport</h2>
 <label>Sesjon<select id="history">${options(state.history,state.chosen)}</select></label>
 ${btn("historical","paper","Generer historisk rapport","soft","Generer historisk rapport",state.chosen==="Ingen sesjoner"?"disabled":"")}
 ${reportLink(state.reports.find(n=>n.slice(20)===state.chosen+"-historisk-rapport.html"))}</section>`;
}
function screen(){
 const top=`<div class="split brewTop"><div class="row"><h1>Bryggedag</h1>${badge(state.name,"blue")}${flow==="run"?badge("Forsøk "+state.attempt):""}</div></div>`;
 if(state.error)return top+`<section class="card pad stack"><h2>Bryggedag utilgjengelig</h2>${msg("Åpne Teknisk → Systemkontroll",state.error,"bad")}${btn("scan","refresh","Kontroller på nytt")}</section>`;
 if(flow==="run")return brew(top);
 if(flow==="idle"){
  const reason=state.dirty?"Lagre eller forkast ulagrede endringer i Templateeditor.":state.name==="Ingen valgt"?"Velg en template.":state.ready?"Klar til start":"Bryggestart er sperret. Se Systemkontroll i Teknisk.";
  return top+`<section class="card stack pad"><h2>Start bryggedag</h2>
  <label>Velg template<select id="selection">${options(state.options,state.name)}</select></label>
  ${cut("Templatestatus",reason)}<div class="row">${btn("start","play","Start bryggedag","primary","Start bryggedag",state.ready&&!state.dirty?"":"disabled")}${btn("refresh","refresh","Oppdater templateliste")}</div>
  <small>Tidslinje, tidsstyring og fasepunkter vises når du starter bryggingen.</small></section>`+historyPanel();
 }
 return top+`<section class="card stack pad"><h2>Bryggedagen er avsluttet</h2>${cut("Status",flow==="completed"?"Fullført":"Avsluttet")}${latestReport()}<div class="row">${btn("generate","paper","Generer rapport")}${btn("prepare","refresh","Klargjør ny bryggedag","primary")}</div></section>`;
}
function system(){
 const a=state.checks,n=a.filter(c=>c.status!=="OK").length;
 const blocked=state.error||a.some(c=>c.blocks_start);
 const stat=(i,name,value,sub,c="")=>`<div class="stat">${tile(i,c)}<div class="flex"><small>${esc(name)}</small><b>${esc(value)}</b><small>${esc(sub)}</small></div></div>`;
 const disk=state.disk, used=Math.round(100*disk.used/disk.total);
 return lead("Systemkontroll","Sist kontrollert "+esc(state.checked),btn("scan","refresh","Kontroller på nytt")+btn("fix","wrench","Gjenopprett normal drift","primary"))+
 `<div class="stats">${stat("shield","Bryggestart",blocked?"Sperret":state.key[0]?"I gang":state.ready&&!state.dirty?"Klar":"Avventer",state.dirty?"Ulagret kladd":state.name,blocked?"bad":"")}
 ${stat("checkcircle","Systemkontroller",(a.length-n)+" av "+a.length+" OK",n+" avvik")}
 ${stat("activity","Aktiv sesjon",state.error?"Uavklart":state.key[0]?state.name:"Ingen",state.attempt?"Forsøk "+state.attempt:state.status,"blue")}
 ${stat("disk","Ledig lagringsplass",(disk.free/1073741824).toFixed(1)+" GiB",used+" % brukt","blue")}</div>
 ${state.error?msg("Driften er sperret",state.error,"bad"):""}
 <section class="card systab"><div class="split toolbar"><h2>Kontrollområder</h2><div class="row">
 <div class="search">${icon("search")}<input type="search" id="query" placeholder="Søk i kontrollene" value="${esc(query)}"></div>
 ${btn("only","","Kun avvik · "+n,only?"soft":"")}${btn("expandall","expand","Vis alle detaljer","mini")}</div></div><div id="checks"></div></section>
 <section class="card stack pad"><h2>Driftsmeldinger</h2>${state.messages.map(m=>cut(m.source,m.message)).join("")||"Ingen driftsmeldinger"}
 ${state.interrupted.map((v,i)=>btn("undoSwap:"+i,"restore","Gjenopprett avbrutt mappebytte · "+v)).join("")}</section>
 <section class="card stack pad"><h2>Sesjonsarkiv</h2>${esc(state.summaries.sesjonsarkiv)}<h2>Rapportarkiv</h2>${esc(state.summaries.rapportarkiv)}
 <details><summary>Vis rapporter</summary>${state.reports.map(reportLink).join("")}</details>
 ${state.reports.length>100?btn("clean","trash","Behold siste 100 rapporter"):""}</section>
 ${!state.key[0]&&!blocked?historyPanel():""}
 <section class="card stack pad"><h2>Sikkerhetskopier av templater</h2>
 <p>Åpne en kopi i Templateeditor for å gjenopprette den.</p>
 ${state.backups.map((r,i)=>`<div class="split">${btn("backup:"+i,"download",r.name,"plain reportLink")}<small>${Math.ceil(r.size/1024)} KiB</small>${btn("remove:"+i,"trash","Slett","mini")}</div>`).join("")||"Ingen sikkerhetskopier ennå"}</section>
 <section class="card stack pad"><details><summary>Teknisk entitetsoversikt · ${Object.keys(state.entities).length}</summary><table id="trace">${Object.entries(state.entities).map(([k,v])=>`<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("")}</table></details></section>`;
}
function filterChecks(){
 shown=state.checks.map((r,i)=>({...r,i})).filter(r=>(!only||r.status!=="OK")&&[r.name,r.group,r.target,r.result].join(" ").toLowerCase().includes(query.toLowerCase()));
 const all=shown.length&&shown.every(r=>openChecks.has(r.i));
 $('[data-a="expandall"] span').textContent=all?"Lukk alle detaljer":"Vis alle detaljer";
 $("#checks").innerHTML=[...new Set(shown.map(r=>r.group))].map(g=>`<section class="controlgroup"><div class="split controltitle">${esc(g)}</div>${shown.filter(r=>r.group===g).map(r=>{
  const open=openChecks.has(r.i),bad=r.status!=="OK";
  return `<div class="control ${open?"open":""}"><button class="checkline" aria-expanded="${open}" data-a="line:${r.i}">${icon(open?"down":"right")}<strong>${esc(r.name)}</strong><span class="sub">${esc(r.result)}</span>${badge(r.status,bad?r.blocks_start?"bad":"warn":"","checkcircle")}</button>
  ${open?`<div class="explanation"><div class="stack">${cut("Kontroll",r.method)}${cut("Funn",r.result)}<pre>${esc(r.target)}</pre></div><div class="stack">${cut("Konsekvens",r.blocks_start?"Bryggestart sperret":"Ingen startsperre fra denne kontrollen")}${cut("Anbefalt tiltak",r.remediation||"Ingen handling nødvendig")}</div></div>`:""}</div>`
 }).join("")}</section>`).join("")||'<p class="pad">Ingen treff.</p>';
}
function draw(){
 watchRail.disconnect();if(!modal.open)links=[];lastLabel="";
 main.innerHTML=page===2?screen():system();
 if(page===2){tick();if($("#pprail"))watchRail.observe($("#pprail"))}
 else filterChecks();
}
function accept(data,force){
 const different=JSON.stringify(data.key)!==JSON.stringify(state?.key);
 if(state&&(data.key[0]!==state.key[0]||data.key[1]!==state.key[1])){
  target="next";note="";modal.close();
 }
 state={...state,...data};
 fmt=new Intl.DateTimeFormat("sv-SE",{timeZone:state.zone,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
 cmd=state.command;
 flow=state.error?"error":state.phase&&state.status!=="idle"&&state.attempt?"run":state.status;
 if(!state.key[0]||["idle","ended","completed"].includes(state.status))flow=state.error?"error":state.status;
 if(flow==="run"){
  phases=state.phases;index=phases.findIndex(p=>p.id===state.phase);started=state.start;
  attempts=phases.map(p=>state.attempts.filter(a=>a.phase===p.id).length);
  const counts={};
  finishedSpans=state.attempts.filter(a=>a.end!=null).map(a=>({i:phases.findIndex(p=>p.id===a.phase),attempt:counts[a.phase]=(counts[a.phase]||0)+1,end:(a.end-started)/1000}));
  paused=state.paused;obs=state.uploads;manualSet=new Set(state.done);
  const n=state.note;
  receipt=n&&{at:new Date(n.at).toLocaleString("nb-NO",{timeZone:state.zone}),phase:state.notePhase+" · forsøk "+n.attempt,point:n.name,text:n.text};
 }
 if(force||different){
  const field=document.activeElement;
  const edit=field?.id==="note"||field?.id==="query";
  const cursor=edit?[field.selectionStart,field.selectionEnd]:null;
  draw();
  const replacement=edit&&$("#"+field.id);
  if(replacement){replacement.focus({preventScroll:true});replacement.setSelectionRange(...cursor)}
 }else tick();
}
async function refresh(full=false){
 if(!port||loading||busy||document.hidden)return;
 loading=true;
 try{
  let data=await rpc("state",{full});
  if(busy)return;
  const changed=!state||JSON.stringify(data.key)!==JSON.stringify(state.key)||data.revision!==state.revision||data.error!==state.error||data.dirty!==state.dirty;
  if(changed&&!full)data=await rpc("state");
  if(busy)return;
  $("#message").textContent="";
  accept(data,full||changed);
 }catch(e){$("#message").textContent=e.message}
 finally{loading=false}
}
window.addEventListener("message",e=>{
 if(port||e.source!==parent||e.data!=="brewday-editor"||!e.ports[0])return;
 port=e.ports[0];
 port.onmessage=({data})=>{
  if(data.context){
   page=data.context.screen==="system"?0:2;
   document.documentElement.dataset.theme=data.context.dark?"dark":"light";
   if(data.init)refresh(true);
  }
  if(data.id){
   const r=requests.get(data.id);if(!r)return;
   requests.delete(data.id);clearTimeout(r.timeout);
   if(data.error)r.reject(Error(data.error));else r.resolve(data.result);
  }
 };
 port.postMessage({kind:"ready"});
 setInterval(()=>refresh(false),1000);
});
document.addEventListener("visibilitychange",()=>refresh(true));


function preview(p){
 links=p.attachments.map(name=>({sid:state.key[0],source:"copy",name}));
 return `<h2>${esc(p.title)}</h2><ol>${p.steps.map(s=>"<li>"+esc(s)+"</li>").join("")}</ol>${fileLinks()}`;
}
const fileLinks=()=>links.map((f,i)=>btn("file:"+i,"paper",f.name,"soft reportLink")).join("");
function observe(key){
 const selected=key||state.next||state.phase;
 const rows=[["s","Hele bryggedagen"],[phase().id,phase().title],...pt(phase()).map(i=>[i.id,i.name])];
 popup("Nytt vedlegg",`<label>Knytt til<select id="scope">${rows.map(([id,n])=>`<option value="${id}" ${id===selected?"selected":""}>${esc(n)}</option>`).join("")}</select></label>
 <p>${esc(phase().title)} · forsøk ${state.attempt}</p>
 <input id="upload" type="file" accept=".pdf,.png,.jpeg,.jpg,.webp,.webm,.mp4" multiple>
 <label>Beskrivelse<textarea id="caption" maxlength="1024"></textarea></label>${btn("addObs","save","Lagre i sesjonen","primary")}`);
}
function observations(){
 links=obs.map(e=>({name:e.file,sid:state.key[0],source:"upload"}));
 popup("Sesjonsdokumentasjon",obs.map((e,i)=>`<section>${cut(e.scope==="session"?"Hele bryggedagen":nameOf(e.point||e.phase)+" · forsøk "+e.attempt,e.caption)}${btn("file:"+i,"paper",e.file,"soft reportLink")}</section>`).join("")||"Ingen vedlegg");
}
const commands={start:"start",prev:"tilbake",next:"neste_fase",confirm:"bekreft_fasepunkt",note:"lagre_fasepunktkommentar",generate:"generer_rapport",refresh:"oppdater_templateliste",finish:"avslutt",reset:"klargjor_ny_bryggedag",historical:"generer_historisk_rapport",cleanNow:"behold_siste_100_rapporter"};
let busy=false,proposal;
async function act(action,key="",value){
 if(busy||!state)return;
 if(action==="close"){modal.close();return}
 const i=Number(key);
 if(action==="column"){
  const h=key==="time"?$("#timeHeading"):$("#pointsHeading");
  h.focus({preventScroll:true});h.parentElement.scrollIntoView({block:"start"});return;
 }
 if(action==="allphases"||action==="showphase")return phaseList(action==="showphase"?i:null);
 if(action==="docs")return docs(key);
 if(action==="observe")return observe(key);
 if(action==="observations")return observations();
 if(action==="line"){if(openChecks.has(i))openChecks.delete(i);else openChecks.add(i);filterChecks();return}
 if(action==="expandall"){const all=shown.every(r=>openChecks.has(r.i));openChecks.clear();if(!all)shown.forEach(r=>openChecks.add(r.i));filterChecks();return}
 if(action==="only"){only=!only;draw();return}
 if(action==="prevAsk")return yes("Tilbake","Starte forrige fase som et nytt forsøk?","prev","Gå tilbake");
 if(action==="stopBrew")return yes("Avslutt bryggedag","Avslutte bryggedagen og stoppe timerne?","finish","Avslutt");
 if(action==="prepare")return yes("Klargjør ny bryggedag","Lag sluttrapport og lukk sesjonen?","reset","Klargjør");
 if(action==="clean")return yes("Slette eldre rapporter?","Bare de 100 nyeste rapportene beholdes.","cleanNow","Slett eldre");
 if(action==="fix"){
  busy=true;
  try{accept(await rpc("scan"),true)}
  catch(e){toast(e.message);return}
  finally{busy=false}
  proposal=state.repair;
  if(!proposal)return popup("Systemkontroll",cut("Status",state.problem||state.error||"Ingen automatisk reparasjon foreslått. Kontroller eventuelle avvik og kjør kontrollen på nytt."));
  const emergency=proposal.kind==="emergency";
  return yes(emergency?"Ingen trygg reparasjon":"Gjenopprett normal drift",state.problem,emergency?"warnEnd":"repair",emergency?"Vurder nødavslutning":"Bekreft");
 }
 if(action==="warnEnd")return yes("Bekreft nødavslutning","Brygget merkes ufullført. Originaljournalen beholdes. Fortsette?","repair","Nødavslutt");
 if(action==="remove"){proposal=state.backups[i].name;return yes("Slett sikkerhetskopi?",proposal,"deleteBackup","Slett")}
 if(action==="undoSwap"){proposal=state.interrupted[i];return yes("Gjenopprett mappe?",proposal,"swap","Gjenopprett")}
 busy=true;
 try{
  if(action==="file")return await mediaIO.show(await mediaIO.get(links[i]));
  if(action==="report")return await mediaIO.show(await mediaIO.get({name:state.reports[i],source:"report"}));
  if(action==="backup")return mediaIO.save(await mediaIO.get({name:state.backups[i].name,source:"backup"}));
  const args={key:state.key,manual:state.manual,value};
  let data;
  if(action==="addObs"){
   const files=[...$("#upload").files];
   if(!files.length)throw Error("Velg fil først");
   const point=$("#scope").value,caption=$("#caption").value;
   for(const file of files){
    await mediaIO.send(file);
    data=await rpc("observe",{...args,point,scope:point==="s"?"session":point.includes("_")?"point":"phase",caption,name:file.name});
   }
  }else if(action==="repair")data=await rpc("repair",{proposal,confirmed:true});
  else if(action==="scan")data=await rpc("scan");
  else if(action==="deleteBackup"||action==="swap")data=await rpc(action==="swap"?"undoSwap":action,{name:proposal,confirmed:true});
  else{
   const command=action==="pause"?(paused?"fortsett":"pause"):commands[action]||action;
   if(action==="note"){
    if(!note.trim()){$("#note").focus();throw Error("Kommentarfeltet er tomt")}
    args.target=target==="next"?"Neste aktuelle fasepunkt":target==="prev"?"Forrige aktuelle fasepunkt":target+" – "+nameOf(target);
    args.text=note;
   }
   data=await rpc("act",{...args,action:command});
   const result=data.command;
   if(!["template","historisk_sesjon"].includes(command)&&result.result!=="Utført")toast(result.reason||result.result);
   else if(action==="note"){note="";toast("Lagret på "+data.note.name)}
   else if(action==="confirm")toast("Bekreftet · "+nameOf(args.manual));
  }
  modal.close();accept(data,true);
 }catch(e){
  if(modal.open){let m=$("#modal .failure");if(!m){m=document.createElement("p");m.className="failure";modal.append(m)}m.textContent=e.message}
  else toast(e.message);
 }finally{busy=false}
}
document.addEventListener("click",e=>{
 const button=e.target.closest("[data-a]");if(!button)return;
 const [a,k]=button.dataset.a.split(":");act(a,k);
});
document.addEventListener("input",e=>{
 if(e.target.id==="note")note=e.target.value;
 if(e.target.id==="target")target=e.target.value;
 if(e.target.id==="query"){query=e.target.value;filterChecks()}
});
document.addEventListener("change",e=>{
 if(e.target.id==="selection")act("template","",e.target.value);
 if(e.target.id==="history")act("historisk_sesjon","",e.target.value);
});
