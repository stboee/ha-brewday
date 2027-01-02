"use strict";
// Use only the connection owned by Lovelace. One transfer at a time per frame.
const mediaIO=(()=>{
  const types={png:"image/png",jpeg:"image/jpeg",jpg:"image/jpeg",webp:"image/webp",mp4:"video/mp4",
               webm:"video/webm",pdf:"application/pdf",zip:"application/zip",html:"text/html"};
  const mime=n=>types[n.split(".").at(-1).toLowerCase()]||"application/octet-stream";
  let queue=Promise.resolve();
  function serially(job){
    const next=queue.then(job);
    queue=next.catch(()=>{});
    return next;
  }
  function send(file,name=file.name){
    return serially(async()=>{
      if(!file.size || file.size>(name==="bundle.zip"?257:128)*1048576) throw Error("Tom eller for stor fil");
      for(let offset=0;offset<file.size;offset+=196608){
        const bytes=new Uint8Array(await file.slice(offset,offset+196608).arrayBuffer());
        let chunk="";
        for(let i=0;i<bytes.length;i+=8192)chunk+=String.fromCharCode(...bytes.subarray(i,i+8192));
        await rpc("put",{name,offset,chunk:btoa(chunk)});
      }
    });
  }
  function get(info){
    return serially(async()=>{
      const chunks=[];
      let offset=0;
      for(;;){
        const reply=await rpc("get",{...info,offset});
        const part=Uint8Array.from(atob(reply.chunk),s=>s.charCodeAt(0));
        if(!part.length)throw Error("Overføringen ble avbrutt");
        chunks.push(part);offset+=part.length;
        if(offset===reply.size)break;
      }
      return new File(chunks,info.name,{type:mime(info.name)});
    });
  }
  function save(file,name=file.name){
    const a=document.createElement("a");
    a.href=URL.createObjectURL(file);a.download=name;
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),60000);
  }
  async function show(file){
    if(file.type==="application/pdf"){
      port.postMessage({kind:"pdf",file});
      return;
    }
    const dialog=document.createElement("dialog");
    dialog.style.cssText="width:min(96vw,1180px);padding:12px;color:var(--ink);background:var(--paper);border-radius:12px";
    const bar=document.createElement("div");
    bar.style.cssText="display:flex;align-items:center;gap:8px;flex-wrap:wrap;overflow-wrap:anywhere;margin-bottom:12px";
    const label=document.createElement("strong");
    label.textContent=file.name;
    bar.append(label);dialog.append(bar);
    const action=(text,fn)=>{let el=document.createElement("button");el.type="button";el.textContent=text;el.onclick=fn;bar.append(el)};
    const url=URL.createObjectURL(file);
    action("Last ned",()=>save(file));
    action("Lukk",()=>dialog.close());
    const report=file.type==="text/html";
    const el=document.createElement(report?"iframe":file.type.startsWith("video/")?"video":"img");
    el.style.cssText="width:100%;height:72dvh;object-fit:contain;border:0;background:#fff";
    if(report){
      el.sandbox="";el.title=file.name;
      el.srcdoc='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'+await file.text();
    }else{
      el.controls=true;el.src=url;el.alt=file.name;
      el.onerror=()=>el.replaceWith("Nettleseren kan ikke vise filen. Bruk Last ned.");
    }
    dialog.append(el);
    document.body.append(dialog);
    dialog.onclose=()=>{dialog.remove();URL.revokeObjectURL(url)};
    dialog.showModal();
  }
  const cover=p=>p.attachments.find(n=>/\.(png|webp|jpe?g)$/i.test(n));
  function procedure(p,link){
    const first=cover(p);
    return `<div class="procedureView ${first?'withImage':''}"><div><ol>${p.steps.map(s=>'<li>'+esc(s)+'</li>').join('')}</ol>
      <div class="mediaLinks">${p.attachments.map((n,i)=>n===first?'':link(n,i)).join('')}</div></div>
      ${first?'<div class="picture">Henter prosedyrebilde …</div>':''}</div>`;
  }
  async function picture(dialog,p,read){
    const name=cover(p),slot=dialog.querySelector('.picture');
    if(!name||!slot)return;
    try{
      const file=await read(name);
      if(!slot.isConnected||!dialog.open)return;
      const img=new Image(), url=URL.createObjectURL(file);
      const free=()=>URL.revokeObjectURL(url);
      dialog.addEventListener('close',free,{once:true});
      img.alt=name;img.src=url;
      const button=document.createElement('button');
      button.type='button';button.title='Forstørr '+name;button.onclick=()=>show(file);
      button.append(img);slot.replaceChildren(button);
      img.onerror=()=>{button.textContent='Kunne ikke vise '+name+'. Åpne vedlegget';free()};
    }catch(e){slot.textContent=name+' · '+e.message}
  }
  return {send,get,save,show,cover,procedure,picture};
})();
