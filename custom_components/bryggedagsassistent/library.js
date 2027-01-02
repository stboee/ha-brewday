// Template library and version archive. The server owns identities, file integrity and locks.
const catalogUI=(()=>{
const host=document.querySelector('#catalog'),root=host.attachShadow({mode:'open'});
root.innerHTML='<link rel="stylesheet" href="library.css"><div id="editNav"></div><main class="wrap" hidden></main><dialog></dialog>';
const $=q=>root.querySelector(q), $$=q=>[...root.querySelectorAll(q)], main=$('main'), modal=$('dialog');
const closeLib=()=>modal.close(),msg=(n,t,c='')=>`<div class="message ${c}">${cut(n,t)}</div>`;
let locked=true,records=[],snapshots=[],issues=[],page=0,filterBy='all',libQuery='',sortMode='new',pending=false;
const libGet=k=>records.find(e=>e.key===k||e.template_id===k),realIds=e=>Object.keys(e.sizes),libSize=e=>arcSize(e.bytes);
const dated=ts=>new Date(ts).toLocaleDateString('nb-NO',{day:'2-digit',month:'2-digit',year:'numeric'});
const labels={extra:'Uregistrert fil',changed:'Endret fil',missing:'Mangler fil',invalid:'Ugyldig fil'};
const issueOf=e=>e.problems.length>1?e.problems.length+' avvik':labels[e.problems[0]?.kind]||'';
const archivedFile=e=>e.aid;
const icons={
  refresh:'M21 4v6h-6M3 20v-6h6M4 9a8.5 8.5 0 0 1 16-1M20 15a8.5 8.5 0 0 1-16 1',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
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
const badge=(text,cls='',sym='')=>`<span class="pill ${cls}">${icon(sym,14)}${esc(text)}</span>`,tile=(i,c='')=>`<span class="icon ${c}">${icon(i,23)}</span>`;
const cut=(name,text)=>`<div><h4>${esc(name)}</h4><p>${esc(text)}</p></div>`;
function popup(title,body,size='',el=modal){
 el.className=size;el.innerHTML=`<div class="head split"><h2>${esc(title)}</h2>${btn('close','close','','plain','Lukk')}</div><div class="pad stack">${body}</div>`;
 if(!el.open)el.showModal();el.scrollTop=0;
}
const libStatus=e=>issueOf(e)?badge(issueOf(e),e.missing!=null?'bad':'warn','alert'):badge('Klar','','checkcircle');
const lockAttr=()=>locked?'disabled':'';
function renderLib(){
 main.innerHTML=`<section class="libraryArea"><div class="split lead"><div><h1>Templatebibliotek</h1><p>Velg Historikk for å følge én template gjennom alle lagrede revisjoner.</p></div>
 <div class="row libTop">${btn('libImport','upload','Importer','','Importer ZIP eller eldre JSON',lockAttr())}${btn('libNew','add','Ny template','primary','Ny template',lockAttr())}</div></div>
 ${locked?`<div class="split message warn lockLine">${cut('Biblioteket er skrivebeskyttet','Avslutt og klargjør bryggedagen for å redigere templater. Du kan fortsatt se filer og eksportere ZIP.')}</div>`:''}
 <section class="card libTable"><div class="split libBar"><div class="row libTabs" id="libTabs"></div>
 <div class="row libSearch"><div class="search">${icon('search',17)}<input id="libSearch" type="search" autocomplete="off" placeholder="Søk i templater …" aria-label="Søk i templater" value="${esc(libQuery)}"></div>
 <select aria-label="Sorter templater" id="libSort">${[['new','Sist endret'],['az','Navn A–Å'],['za','Navn Å–A'],['size','Flest vedlegg']].map(([v,n])=>`<option value="${v}" ${v===sortMode?'selected':''}>${n}</option>`).join('')}</select></div></div>
 <div class="libGrid libHead"><span>Template</span><span>Sist endret</span><span>Vedlegg</span><span>Status</span><span>Handlinger</span></div><div id="libRows"></div></section>
 <section class="card libBase split"><div class="row">${tile('layers','blue')}<div><h3>IPL <span class="libTag">Innebygd original</span></h3><small>Referanse fra 26.09.2026. Originalen beholdes.</small></div></div>${btn('libOrigin','copy','Åpne som kopi','','Åpne IPL som kopi',lockAttr())}</section>
 <div class="foot split"><span>${icon('info',15)} Velg template på Bryggedag før start. Eksporter ZIP for en separat sikkerhetskopi.</span></div></section>`;
 $('#libSearch').oninput=e=>{libQuery=e.target.value;libFilter()};$('#libSort').onchange=e=>{sortMode=e.target.value;libFilter()};libFilter()
}
function libFilter(){
 const count=records.filter(issueOf).length;
 $('#libTabs').innerHTML=[['all','Alle',records.length],['ok','Klare',records.length-count],['error','Med avvik',count]].map(([id,n,c])=>`<button data-a="libFilter:${id}" aria-pressed="${id===filterBy}">${n} <b>${c}</b></button>`).join('');
 const list=records.filter(e=>(filterBy==='all'||!!issueOf(e)===(filterBy==='error'))&&e.name.toLowerCase().includes(libQuery.trim().toLowerCase())).sort((a,b)=>sortMode==='new'?b.ts-a.ts:sortMode==='size'?realIds(b).length-realIds(a).length:a.name.localeCompare(b.name,'nb')*(sortMode==='az'?1:-1));
 $('#libRows').innerHTML=list.map(e=>{
  const k=e.key,bad=issueOf(e),ids=realIds(e);
  const cmd=(c,g,s,disabled=locked)=>btn('lib'+c+':'+k,g,'','plain',s,disabled?'disabled':'');
  return `<article class="libGrid libItem"><button class="libName plain" data-a="libDetail:${k}" title="Vis filer og detaljer">${tile('box',bad?e.missing!=null?'bad':'warn':'')}<span><strong>${esc(e.name)}</strong><small>${e.stats[0]} faser · ${e.stats[3]} prosedyrer · Rev. ${e.rev}</small></span></button>
  <span class="libDate">${dated(e.ts)}</span>
  <button class="plain libFiles" data-a="libDetail:${k}" title="Vis innholdet i mappen">${icon('link',16)} ${ids.length}<small>· ${libSize(e)}</small></button>
  <button data-a="libDetail:${k}" class="plain libState" title="Vis filstatus">${libStatus(e)}</button>
  <div class="libTools">${revButton(e,'revRow')}${cmd('Copy','copy','Kopier template',locked||bad)}${cmd('Rename','edit','Endre navn',locked||bad)}${cmd('Zip','download',bad?'Avklar filavvik før eksport':'Eksporter ZIP',bad)}${cmd('Delete','trash','Slett template')}<i></i>
  ${btn('lib'+(bad||locked?'Detail':'Open')+':'+k,'',bad?'Se avvik':locked?'Vis filer':'Åpne',bad?'fix':'soft')}</div></article>`
 }).join('')||`<div class="stack libNone"><h3>${records.length?'Ingen treff':'Biblioteket er tomt'}</h3>${records.length?btn('libClear','refresh','Vis alle','plain'):btn('libNew','add','Ny template','soft','Opprett',lockAttr())}</div>`
}
const arc={marked:new Set(),sort:'desc',q:'',from:'',until:'',status:'all',next:0};
Object.assign(icons,{
 arcBox:'M3 4h18v5H3z M5 9v11h14V9 M10 13h4',
 arcBack:'M20 12H4m7-7-7 7 7 7',
 arcCheck:'M3 6l1.5 1.5L7 4 M3 12l1.5 1.5L7 10 M3 18l1.5 1.5L7 16 M11 6h10m-10 6h10m-10 6h10',
 arcSort:'M6 20V4m-4 4 4-4 4 4 M18 4v16m-4-4 4 4 4-4'
});
const arcSize=b=>b<1048576?(b?Math.ceil(b/1024):0)+' kB':(b/1048576).toLocaleString('nb-NO',{minimumFractionDigits:2,maximumFractionDigits:2})+' MB';
const arcBytes=rows=>rows.reduce((n,e)=>n+e.bytes,0);
const arcCount=n=>n+(n===1?' versjon':' versjoner');
const arcTime=t=>{const d=new Date(t);return pad(d.getHours())+':'+pad(d.getMinutes())};
const arcDay=t=>{let d=new Date(t);return [d.getFullYear(),pad(d.getMonth()+1),pad(d.getDate())].join('-')};
const arcWhen=e=>dated(e.archived)+' kl. '+arcTime(e.archived);
const arcLabel=e=>e.name+' · rev. '+e.rev+' · '+arcWhen(e);
const arcRetired=e=>!libGet(e.key);
const arcFind=id=>snapshots.find(e=>e.aid===id);
const arcExtra=e=>e.problems.some(x=>x.kind==="extra");
const arcSorts=[['desc','Nyeste først'],['asc','Eldste først'],['az','Navn A–Å'],['za','Navn Å–A'],['big','Største først'],['small','Minste først']];
const arcStatuses=[['all','Alle templater'],['active','I biblioteket'],['deleted','Slettede templater'],['manual','Uregistrerte filer']];
const arcOptions=(items,val)=>items.map(([k,t])=>`<option value="${k}" ${k===val?'selected':''}>${t}</option>`).join('');
function arcReset(){Object.assign(arc,{q:'',from:'',until:'',status:'all',sort:'desc'});arc.marked.clear()}
function arcVisible(){
 const q=arc.q.trim().normalize().toLocaleLowerCase('nb');
 return snapshots.filter(e=>{
  const day=arcDay(e.archived);
  if((arc.from&&day<arc.from)||(arc.until&&day>arc.until))return false;
  if(arc.status==='deleted'&&!arcRetired(e)||arc.status==='active'&&arcRetired(e)||arc.status==='manual'&&!arcExtra(e))return false;
  return [e.name,libGet(e.key)?.name||''].some(n=>n.normalize().toLocaleLowerCase('nb').includes(q))
 }).sort((a,b)=>{
  const diff=arc.sort==='az'||arc.sort==='za'?a.name.localeCompare(b.name,'nb',{numeric:true})*(arc.sort==='za'?-1:1):
   arc.sort==='big'||arc.sort==='small'?(b.bytes-a.bytes)*(arc.sort==='small'?-1:1):
   arc.sort==='asc'?a.archived-b.archived:b.archived-a.archived;
  return diff||b.archived-a.archived||b.rev-a.rev
 })
}
function archivePage(){
 main.innerHTML=`<section id="archive" class="libraryArea">

 <div class="split arTitle"><div><div class="row"><h1>Versjonsarkiv</h1>${btn('arcHelp','info','','plain mini','Om versjonsarkivet')}</div><p>Merk versjoner for eksport eller sletting. Ingen slettes automatisk.</p></div>
 <div class="arTotal">${tile('arcBox')}<div><strong>${arcCount(snapshots.length)}</strong><small>Fra ${new Set(snapshots.map(x=>x.key)).size} ${new Set(snapshots.map(x=>x.key)).size===1?"template":"templater"}</small></div><div title="ZIP-filer på disk"><strong>${arcSize(arcBytes(snapshots))}</strong><small>Samlet størrelse</small></div></div></div>
 ${locked?`<div class="message warn split lockLine">${cut('Bryggedagen er aktiv','Du kan se og eksportere arkiverte versjoner. Avslutt og klargjør bryggedagen før du sletter eller gjenoppretter dem.')}</div>`:''}
 <section class="card arcList" aria-label="Arkiverte versjoner av templater">
 <div class="arcFilters">
 <label class="arcQuery">Templatenavn<span>${icon('search',17)}<input autocomplete="off" type="search" id="arcQuery" placeholder="Søk i templater …" value="${esc(arc.q)}"></span></label>
 <label>Vis<select id="arcStatus">${arcOptions(arcStatuses,arc.status)}</select></label>
 <label>Fra dato<input type="date" id="arcFrom" value="${arc.from}"></label><label>Til dato<input type="date" id="arcUntil" value="${arc.until}"></label>
 <label>Sorter etter<select id="arcSort">${arcOptions(arcSorts,arc.sort)}</select></label>
 ${btn('arcReset','refresh','Nullstill','plain','Nullstill filtre og sortering')}
 </div>
 <div class="arcBar">
 <label class="arcAll"><input type="checkbox" id="arcAll">Merk alle viste <span id="arcShown"></span></label>
 <div class="arcSelected"><strong id="arcSummary" role="status"></strong>${btn('arcClear','close','','plain mini','Fjern markering')}</div>
 <div class="arcTools">${btn('arcQuick','arcCheck','Hurtigvalg','','Hurtigvalg',lockAttr())}${btn('versBatch','download','Eksporter valgte','','Eksporter valgte','disabled')}${btn('arcDelete','trash','Slett valgte','danger','Slett valgte','disabled')}</div>
 </div>
 <div class="arcColumns arcHead"><span></span><span>Template</span><span>Arkivert</span><span>Årsak</span><span>Størrelse</span><span>Handlinger</span></div>
 <div id="arcRows"></div>
 </section>
 <div class="foot split"><span>${icon('info',15)} &nbsp; Gjenoppretting oppretter en selvstendig kopi.</span><span>Størrelse på disk.</span></div>
 </section>`;
 function refilter(){
  let had=arc.marked.size;arc.marked.clear();arcTable();
  if(had)toast('Markeringen ble fjernet da du endret filteret.')
 }
 $('#arcQuery').oninput=e=>{arc.q=e.target.value;refilter()};
 for(const [id,prop] of [['#arcStatus','status'],['#arcFrom','from'],['#arcUntil','until']])$(id).onchange=e=>{arc[prop]=e.target.value;refilter()};
 $('#arcSort').onchange=e=>{arc.sort=e.target.value;arcTable()};
 $('#arcAll').onchange=ev=>{arcMark(ev.target.checked?arcVisible():[])};
 $('#arcRows').onchange=ev=>{
  if(!ev.target.matches('[data-arc]'))return;
  const id=ev.target.dataset.arc;
  if(ev.target.checked)arc.marked.add(id);else arc.marked.delete(id);
  arcSelection()
 };
 arcTable()
}
function arcTable(){
 const visible=arcVisible();
 $('#arcRows').innerHTML=visible.map(e=>{
  const id=e.aid,deleted=arcRetired(e),renamed=!deleted&&e.name!==libGet(e.key).name;
  const special=arcExtra(e);
  return `<article class="arcColumns arcRow">
  <label class="arTick"><input type="checkbox" aria-label="Merk ${esc(arcLabel(e))}" data-arc="${id}"></label>
  <button class="arName plain" data-a="arcView:${id}" title="Vis innhold og detaljer">
  ${tile('arcBox',special?'warn':deleted?'arGray':'')}<span><strong>${esc(e.name)}</strong>
  <small>Rev. ${e.rev} · ${realIds(e).length} vedlegg${renamed?' · Tidligere navn':''}</small></span></button>
  <span class="arDate">${dated(e.archived)} <small>${arcTime(e.archived)}</small></span>
  <span class="arWhy">${esc(e.why)}${deleted?badge('Template slettet','arGray'):''}${issueOf(e)?badge(issueOf(e),'warn','alert'):''}</span>
  <span class="arSize">${arcSize(e.bytes)}</span>
  <div class="arBtns">${revButton(e,'revSmall')}${btn('versZip:'+id,'download','','plain arZip','Eksporter ZIP · '+arcLabel(e))}${btn('arcRestore:'+id,'restore','Gjenopprett','mini','Gjenopprett som kopi',lockAttr())}${btn('arcRemove:'+id,'trash','','plain','Slett arkivert versjon av '+arcLabel(e),lockAttr())}</div>
  </article>`
 }).join('')||`<div class="stack libNone">${tile('arcBox')}<h3>${snapshots.length?(arc.from&&arc.until&&arc.from>arc.until?'Fra-datoen er etter til-datoen':'Ingen versjoner passer til filtrene'):'Ingen versjoner'}</h3>${snapshots.length?btn('arcReset','refresh','Nullstill filtre','plain'):btn('arcBack','arcBack','Til templatebiblioteket','plain')}</div>`;
 arcSelection()
}
function arcSelection(){
 const visible=arcVisible(),sel=visible.filter(e=>arc.marked.has(e.aid)),n=sel.length,all=$('#arcAll');
 all.disabled=!visible.length;all.indeterminate=n>0&&n<visible.length;all.checked=n>0&&n===visible.length;
 $('#arcShown').textContent='('+visible.length+')';
 $('#arcSummary').textContent=n?`${n} valgt · ${arcSize(arcBytes(sel))}`:'Ingen valgt';
 $('.arcBar').classList.toggle('marked',!!n);
 $('[data-a="arcClear"]').hidden=!n;
 $('[data-a="arcDelete"]').disabled=locked||!n;$('[data-a="versBatch"]').disabled=!n;
 $('[data-a="arcQuick"]').disabled=locked||!visible.length;
 for(const input of $$('[data-arc]')){
  input.checked=arc.marked.has(input.dataset.arc);
  input.closest('.arcRow').classList.toggle('arOn',input.checked)
 }
}
function arcMark(rows){arc.marked=new Set(rows.map(e=>e.aid));arcSelection()}
function arcQuickList(mode,before=''){
 const visible=arcVisible();
 if(mode==='date')return before?visible.filter(e=>arcDay(e.archived)<before):[];
 if(mode==='deleted')return visible.filter(arcRetired);
 // Determine recency over all revisions of the same original, before filtering.
 const ranks=new Map(),keep=new Set();
 for(const e of [...snapshots].sort((a,b)=>b.archived-a.archived||b.rev-a.rev)){
  const rank=(ranks.get(e.template_id)||0)+1;ranks.set(e.template_id,rank);
  if(rank<=Number(mode))keep.add(e.aid)
 }
 return visible.filter(e=>!keep.has(e.aid))
}
function arcQuick(){
 const action=(m,g,t)=>{const n=arcQuickList(m).length;return `<button class="arOption" data-a="arcPick:${m}" ${n?'':'disabled'}>${icon(g,20)}<span>${t}</span>${badge(n)}${icon('right')}</button>`};
 popup('Hurtigvalg',`<p>Hurtigvalg erstatter markeringen blant de viste versjonene. Gjennomgå utvalget før du velger «Slett valgte».</p>
 <div class="arQuick">${action('1','restore','Merk alle unntatt den nyeste per template')}${action('3','layers','Merk alle unntatt de tre nyeste per template')}${action('deleted','box','Merk versjoner av slettede templater')}</div>
 <div class="arcDatePick"><label>Merk versjoner eldre enn<input type="date" id="arBefore"></label>${btn('arcPick:date','check','Merk','soft','Merk versjoner før valgt dato','disabled')}</div>
 <small>De nyeste versjonene beregnes ut fra hele historikken, også når du filtrerer eller en template har skiftet navn. Ingen versjoner slettes i dette vinduet.</small>`);
 $('#arBefore').oninput=ev=>{const n=arcQuickList('date',ev.target.value).length,b=$('[data-a="arcPick:date"]');b.disabled=!n;b.querySelector('span').textContent='Merk ('+n+')'}
}
function arcConfirm(rows){
 if(locked||!rows.length)return;
 const total=arcSize(arcBytes(rows)),desc=arcCount(rows.length),manual=rows.filter(issueOf);
 const warning=manual.length?`<div class="message warn arRisk"><h4>${icon('alert')} Dette kan være eneste kopi</h4>
 <p>Disse versjonene hadde filavvik. De kan gå tapt ved sletting.</p>
 <ul>${manual.map(e=>e.extra.map(i=>`<li><b>${esc(i)}</b> · ${esc(e.name)} · rev. ${e.rev}</li>`).join('')).join('')}</ul>
 <label><input type="checkbox" id="arcAcknowledge">Jeg forstår at filene kan gå tapt.</label></div>`:'';
 popup('Slett '+desc+'?',`<p>Du fjerner <b>${desc} · ${total}</b> permanent fra arkivet. Templater og bryggesesjoner beholdes. Slettingen oppretter ingen ny versjon.</p>
 <div class="arConfirmList" tabindex="0">${rows.map(e=>`<div><span><strong>${esc(e.name)}</strong><small>Rev. ${e.rev} · ${arcWhen(e)} · ${esc(e.why)}</small></span><span>${arcSize(e.bytes)}</span></div>`).join('')}</div>${warning}
 <div class="split cut">${btn('close','','Avbryt')}${btn('arcCommit','trash','Slett permanent','arDanger','Slett permanent',manual.length?'disabled':'')}</div>`,'arConfirm');
 const ack=$('#arcAcknowledge'),go=$('[data-a="arcCommit"]');
 if(ack)ack.onchange=()=>go.disabled=!ack.checked;
 go.onclick=()=>run(async()=>{
   if(!go.disabled&&!locked&&modal.open)await change('purge',{items:rows.map(ref),confirmed:true,risk:!!ack?.checked},'Versjonene er slettet');
 });
}
const revWhen=t=>dated(t)+' kl. '+arcTime(t);
const versionList=id=>[...records,...snapshots].filter(e=>e.template_id===id).sort((a,b)=>b.rev-a.rev);
const revButton=(e,cls='')=>btn('versHistory:'+e.template_id,'revHistory',cls==='revSmall'?'':'Historikk',cls,'Versjonshistorikk for '+e.name);
Object.assign(icons,{revHistory:'M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l3 2',revFolder:'M3 5h7l2 2h9v13H3zM3 11h18'});
function revDetails(e){
 const live=!e.aid;
 const items=[
  ['Faser',e.stats[0]],['Fasepunkter',e.stats[1]],['Timere',e.stats[2]],['Prosedyrer',e.stats[3]],['Vedlegg',realIds(e).length],['Størrelse',libSize(e)]
 ];
 return `<details class="revLine ${live?'revLive':''}">
 <summary><span class="revNumber">${icon('right',14)}<b>${e.rev}</b></span>
 <span class="revDescription"><strong>${esc(e.name)}</strong><small>${esc(e.event)}${live?'<em>Gjeldende</em>':''}${issueOf(e)?'<em class="warn">'+esc(issueOf(e))+'</em>':''}</small></span>
 <span class="revDate">${dated(e.ts)}<small>${arcTime(e.ts)}</small></span>
 ${items.map(([k,v])=>`<span class="revValue"><span>${k}</span>${v}</span>`).join('')}</summary>
 <div class="revMore">
 <div class="revMoreTop"><div><strong>${live?'Gjeldende template':'Arkivert '+revWhen(e.archived)}</strong>
 <small>${live?'Sist lagret '+revWhen(e.ts):'Årsak til arkivering · '+esc(e.why)}</small></div>
 ${live?(issueOf(e)?btn('libDetail:'+e.key,'alert','Se avvik','mini'):btn('libZip:'+e.key,'download','Eksporter ZIP','mini')):btn('versZip:'+e.aid,'download','Eksporter ZIP','mini')}</div>
 <div class="revPath">${icon(live?'box':'arcBox',16)} ${esc(live?'templates/'+e.name+'/'+e.name+'.json':'template-versions/'+archivedFile(e))}</div>
 ${e.source?`<p>Kilde · ${esc(e.source.name)} · rev. ${e.source.revision}</p>`:''}
 ${realIds(e).length?`<div class="revMedia">${fileButtons(e)}</div>`:''}
 </div></details>`
}
function versHistory(id,hasDraft=false){
 const rows=versionList(id);
 if(!rows.length)return popup('Versjonshistorikk',msg('Ingen lagrede versjoner','Lagre templaten første gang for å opprette revisjon 1 og gi den en egen ID.'));
 const top=rows[0],live=!top.aid,last=top.rev,missing=last-rows.length,source=top.source;
 popup('Versjonshistorikk',`<div class="revIntro">
 <div><h3>${esc(top.name)}</h3><p>${rows.length} ${rows.length===1?'lagret versjon':'lagrede versjoner'} · Opprettet ${revWhen(Date.parse(top.created_at))}${!live?' · Template slettet':''}</p></div>
 <div class="revID"><small>Fast template-ID</small><code>${esc(id)}</code></div></div>
 ${hasDraft?msg('Du har ulagrede endringer','Historikken viser bare lagrede versjoner.','warn'):''}
 ${source?`<div class="revOrigin">${icon('copy')}<span>Basert på <b>${esc(source.name)}</b> · rev. ${source.revision}</span>${versionList(source.template_id).length?btn('versHistory:'+source.template_id,'revHistory','Vis opphav','mini plain'):''}</div>`:''}
 ${missing>0?`<small>${missing===1?'Én tidligere revisjon er':'Flere tidligere revisjoner er'} fjernet fra arkivet. Revisjonsnumrene er beholdt.</small>`:''}
 <div class="revBox">
 <div class="revColumns"><span>Rev.</span><span>Templatenavn</span><span>Lagret</span><span>Faser</span><span>Fasepunkter</span><span>Timere</span><span>Prosedyrer</span><span>Vedlegg</span><span>Størrelse</span></div>
 ${rows.map(revDetails).join('')}</div>
 <div class="revFoot">${icon('info',16)}<span>Velg en revisjon for å se detaljer og vedlegg. Faser, fasepunkter og timere telles når de er aktive.</span></div>`,'revDialog');
}

const ref=({aid,token})=>({aid,token});
const live=e=>({file:e.file,rev:e.digest});
function mapRow(e){
 const extra=e.problems.map(p=>p.name),missing=e.problems.find(p=>p.kind==='missing');
 return {...e,extra,missing,name:stem(e.file),rev:e.revision,key:e.aid?e.template_id:e.file,source:e.derived_from,ts:Date.parse(e.updated_at)};
}
async function refresh(){
 const data=await rpc("inventory");
 records=data.rows.map(mapRow);snapshots=data.versions.map(mapRow);
 locked=data.locked||context.locked;issues=data.issues;
 files=records.map(e=>e.file);
 const previous=new Map(snapshots.map(p=>[p.template_id+':'+p.rev,p]));
 for(const e of [...records,...snapshots]){
  const prev=previous.get(e.template_id+':'+(e.rev-1));
  e.event=e.rev===1?(e.source?'Kopi':'Opprettet'):prev?.why==='Navneendring'?'Nytt navn':prev?.why==='Retting'?'Filavvik rettet':'Endret';
 }
}
function navigation(){
 const tab=(n,g,t)=>btn('page:'+n,g,t,page===n?'current':'',t,page===n?'aria-current="page"':'');
 $('#editNav').innerHTML=`<div class="wrap editNavWrap"><div class="editTabs">${tab(3,'revFolder','Templatebibliotek')}${tab(4,'arcBox','Versjonsarkiv')}</div>
 <div class="editNavActions">${page===1?btn('history','revHistory','Historikk','plain')+btn('export','download','Eksporter ZIP','plain'):btn('refresh','refresh','','plain','Oppdater fra Home Assistant')}${btn('theme',dark?'sun':'moon','','plain','Bytt fargetema')}</div></div>`;
 host.dataset.theme=dark?'dark':'light';
 main.hidden=page===1;
}
function show(n){
 page=n;navigation();
 if(n===4)archivePage();else if(n===3)renderLib();else main.replaceChildren();
 if(n!==1&&issues.length)main.insertAdjacentHTML('afterbegin',msg("Mapper eller versjoner som ikke kan leses",issues.map(i=>i.file+' · '+i.error).join(' / ')+' — Kontroller originalene manuelt. Eksporter teknisk systeminformasjon fra Systemkontroll.','bad'));
}
async function visit(n){
 await refresh();
 if(n===4)arcReset();
 if(n===3){filterBy='all';libQuery=''}
 closeLib();dirty=false;ready=true;remember();show(n);gate();window.scrollTo(0,0);
}
async function run(fn){
 if(pending||busy)return;
 pending=true;root.host.setAttribute('aria-busy','true');
 try{await fn()}catch(e){popup('Kunne ikke fullføre',msg('Kontroller biblioteket',e.message,'bad')+btn('refresh','refresh','Oppdater'))}
 finally{pending=false;root.host.removeAttribute('aria-busy')}
}
async function change(op,p,msg){
 if(locked)throw Error("Editoren er låst");
 const answer=await rpc(op,p);
 await visit(page);toast(msg);
 return answer;
}
function fileButtons(e){
 const idx=[...records,...snapshots].indexOf(e);
 return realIds(e).map((n,i)=>btn('view:'+idx+':'+i,'note',n+' · '+arcSize(e.sizes[n]),'mini plain',n,e.problems.some(p=>p.name===n&&p.kind==='invalid')?'disabled':'')).join('');
}
async function view(e,i){
 const name=realIds(e)[i];
 const params=e.aid?{source:'versionFile',...ref(e)}:e.problems.length?{source:'deviation',file:e.file,token:e.token}:{source:'template',template:e.file,rev:e.digest};
 return mediaIO.show(await mediaIO.get({name,...params}));
}
const cancel=()=>btn('close','','Avbryt');
function details(e){
 const archived=!!e.aid;
 const info=archived?'Arkivert '+arcWhen(e)+' · '+e.why:dated(e.ts);
 popup(e.name,`<div class="split">${libStatus(e)}<small>Rev. ${e.rev} · ${esc(info)} · ${libSize(e)}</small></div>
 ${e.problems.length?msg(issueOf(e),e.problems.map(p=>p.name+' · '+labels[p.kind]).join(' / ')+(archived?' — Gjenopprett som kopi for å behandle avvikene.':' — Redigering, eksport og bryggestart krever at avvikene avklares.'),'warn'):''}
 <h3>Innhold</h3><div class="libPath row">${icon('note')}${esc(e.file)}</div><div class="row">${fileButtons(e)}</div>
 <div class="row">${revButton(e)}${archived?btn('versZip:'+e.aid,'download','Eksporter ZIP'):!issueOf(e)?btn('libZip:'+e.key,'download','Eksporter ZIP'):''}</div>
 <div class="split cut">${archived?btn('arcRemove:'+e.aid,'trash','Slett','danger','Slett',lockAttr())+btn('arcRestore:'+e.aid,'restore','Gjenopprett som kopi','primary','Gjenopprett som kopi',lockAttr()):issueOf(e)?btn('fix:'+e.key,'check','Avklar filavvik','primary','Avklar filavvik',lockAttr()):btn('libOpen:'+e.key,'edit','Åpne i editor','primary','Åpne i editor',lockAttr())}</div>`,'wide')
}
async function resolve(e){
 const row=await rpc('deviations',{file:e.file});
 if(row.token!==e.token)throw Error('Mappen er endret. Hent oppdatert filstatus.');
 const actions=(p,i)=>{
  const registered=Object.hasOwn(row.expected,p.name);
  const options=registered?[...(row.recover[p.name]?[['recover','Hent identisk fil fra rev. '+row.recover[p.name].revision]]:[]),...(p.kind==='changed'?[['accept','Godta endret fil og oppdater kontrollsummen']]:[]),['upload','Last opp erstatning med samme filtype'],['unlink','Fjern alle koblinger til filen']]:
    [...(p.kind==='extra'?[['link','Knytt til en prosedyre']]:[]),['archive','Flytt ut av templaten og behold i Versjonsarkiv']];
  return `<div class="entry"><b>${esc(p.name)} · ${labels[p.kind]}</b>${registered?'<p>Brukes i '+esc(row.uses[p.name].join(', '))+'</p>':''}
  <label>Handling<select id="how${i}">${arcOptions([['','Velg handling'],...options],'')}</select></label>
  <label hidden>Fase eller fasepunkt<select id="link${i}">${row.targets.map((n,j)=>n?`<option value="${j}">${esc(n)}</option>`:'').join('')}</select></label>
  <label hidden>Erstatningsfil<input type="file" id="replace${i}"></label></div>`;
 };
 popup('Avklar filavvik',`<h3>${esc(e.name)}</h3>${row.problems.map(actions).join('')}<small>Hvis du fjerner siste vedlegg fra en prosedyre uten trinn, fjernes også den tomme prosedyren.</small><p id="notice" role="alert"></p><div class="split cut">${cancel()}${btn('review','check','Se endringer','primary')}</div>`,'wide');
 row.problems.forEach((p,i)=>{
  const select=$('#how'+i);
  select.onchange=()=>{for(const [id,value] of [['link','link'],['replace','upload']])$('#'+id+i).parentElement.hidden=select.value!==value};
 });
 $('[data-a="review"]').onclick=()=>run(async()=>{
  const choices=[],text=[];
  for(const [i,p] of row.problems.entries()){
   const sel=$('#how'+i),action=sel.value,choice={action,name:p.name};
   if(!action){$('#notice').textContent='Velg handling for alle avvik.';return}
   let title=sel.selectedOptions[0].text;
   if(action==='link'){
    const t=$('#link'+i);choice.index=Number(t.value);title+=' · '+t.selectedOptions[0].text;
   }
   if(action==='recover')Object.assign(choice,row.recover[p.name]);
   if(action==='upload'){
    const f=$('#replace'+i).files[0];
    if(!f){$('#notice').textContent='Velg erstatningsfil.';return}
    await mediaIO.send(f,p.name);choice.digest=(await rpc('digest',{name:p.name})).digest;title+=' · '+f.name;
   }
   choices.push(choice);text.push(esc(p.name+' · '+title));
  }
  popup('Godkjenn endring',`<h3>${esc(e.name)}</h3>${text.join('<br>')}${msg('Før endringen','Hele mappen arkiveres slik den er nå. Bare denne templaten endres.')}<div class="split cut">${cancel()}${btn('confirmFix','check','Godkjenn endring','primary')}</div>`);
  $('[data-a="confirmFix"]').onclick=()=>run(()=>change('resolve',{file:e.file,token:row.token,choices,confirmed:true},'Filavvik rettet'));
 });
}
function nameChange(op,e){
 const title={copy:'Kopier template',rename:'Endre navn',restore:'Gjenopprett som kopi'}[op];
 closeLib();
 askName(title,op==='rename'?e.name:uniqueName(e.name.slice(0,120)+'-kopi'),title,n=>run(async()=>{
  const target=asFile(n);
  await change(op,op==='restore'?{file:target,...ref(e)}:{...live(e),target},title+' · '+n);
 }),op==='rename'?e.file:'');
}
async function handle(a,k,i){
 const e=libGet(k),v=arcFind(k),marked=()=>arcVisible().filter(x=>arc.marked.has(x.aid));
 switch(a){
 case 'theme':dark=!dark;navbar();navigation();break;
 case 'page':case 'arcBack':case 'refresh':{
  const n=a==='refresh'?page:Number(k)||3;
  if(page===1)return leaveEditor(()=>setTimeout(()=>run(()=>visit(n)),0));
  return visit(n);
 }
 case 'history':await refresh();return versHistory(base.identity?.template_id,dirty);
 case 'export':return exportChoice();
 case 'versHistory':return versHistory(k);
 case 'libFilter':filterBy=k;return libFilter();
 case 'libClear':libQuery='';filterBy='all';return renderLib();
 case 'libNew':return action('new');
 case 'libImport':return importFile();
 case 'libOrigin':return sampleCopy();
 case 'libOpen':closeLib();return openFile(e.file);
 case 'libDetail':return details(e);
 case 'libCopy':return nameChange('copy',e);
 case 'libRename':return nameChange('rename',e);
 case 'libDelete':
  return confirmIt('Slett template?',msg(e.name,'Hele mappen flyttes til Versjonsarkiv. Tidligere bryggedager beholdes.')+(issueOf(e)?msg('Mappen har filavvik','Avvikene følger med i versjonen. Kontroller filene før eventuell permanent sletting.','warn'):''),'Slett',()=>run(()=>change('delete',{...live(e),token:e.token,confirmed:true},'Templaten er arkivert')),true);
 case 'libZip':return mediaIO.save(await mediaIO.get({source:'export',name:e.file,rev:e.digest}),e.name+'.zip');
 case 'fix':return resolve(e);
 case 'view':return view([...records,...snapshots][Number(k)],Number(i));
 case 'arcView':return details(v);
 case 'arcRestore':return nameChange('restore',v);
 case 'versZip':return mediaIO.save(await mediaIO.get({source:'backup',name:v.aid,...ref(v)}));
 case 'versBatch':return mediaIO.save(await mediaIO.get({source:'versions',name:'Brewday-versjoner.zip',items:marked().map(ref)}));
 case 'arcDelete':return arcConfirm(marked());
 case 'arcRemove':return arcConfirm([v]);
 case 'arcQuick':return arcQuick();
 case 'arcPick':arcMark(arcQuickList(k,$('#arBefore').value));return closeLib();
 case 'arcReset':arcReset();return archivePage();
 case 'arcClear':return arcMark([]);
 case 'arcHelp':return popup('Om versjonsarkivet',cut('Lokal historikk','Lagring, navneendring, retting og sletting arkiverer forrige versjon. Gjenoppretting lager en selvstendig kopi.')+cut('Sikkerhetskopi','Eksporter ZIP og oppbevar filen separat. Eksporter valgte samler enkeltversjoner i én ZIP. Pakk ut denne før import.')+cut('Rydding','Hurtigvalg markerer bare viste versjoner. Permanent sletting kan ikke angres.'));
 }
}
root.addEventListener('click',ev=>{
 const el=ev.target.closest('button[data-a]');
 if(!el||el.disabled||el.onclick)return;
 if(el.dataset.a==='close')return closeLib();
 run(()=>handle(...el.dataset.a.split(':')));
});
root.addEventListener('keydown',e=>e.stopPropagation());
return {visit,show,refresh,navigation,get editing(){return page===1},get page(){return page}};
})();
