const $=id=>document.getElementById(id);
function setupSheets(){
  const local=["127.0.0.1","localhost","[::1]"].includes(location.hostname);
  const sources={
    student:"/m", camera:"/station",
    settings:local?"http://127.0.0.1:8010/settings":"/settings"
  };
  const links=[...document.querySelectorAll("[data-sheet]")];
  const wall=$("classWall");
  let active="",teacherY=0;
  const compact=()=>wall.contentDocument?.documentElement.classList.toggle("compact",active!=="display");
  function show(name){
    if(!links.some(link=>link.dataset.sheet===name))name="teacher";
    if(active===name)return;
    if(active==="teacher")teacherY=window.scrollY;
    Voice.stop();
    $("reading").close();
    active=name;
    const display=name==="display";
    document.documentElement.classList.toggle("presenting",display);
    $("teacherSheet").hidden=!(display||name==="teacher");
    $("displayBar").hidden=!display;
    for(const link of links){
      if(link.dataset.sheet===name)link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    }
    for(const [id,url] of Object.entries(sources)){
      const frame=$(id+"Sheet");
      const wasVisible=!frame.hidden;
      frame.hidden=id!==name;
      if(!frame.hidden&&!frame.hasAttribute("src"))frame.src=url;
      else if(frame.hasAttribute("src")&&wasVisible===frame.hidden)
        frame.contentWindow.postMessage({sheetVisible:!frame.hidden},new URL(url,location.href).origin);
    }
    compact();
    window.scrollTo(0,name==="teacher"?teacherY:0);
    if(display)$("backToTeacher").focus({preventScroll:true});
  }
  function switchTo(name){
    history.replaceState(null,"",location.pathname+location.search+(name==="teacher"?"":"#"+name));
    show(name);
  }
  links.forEach(link=>link.onclick=e=>{e.preventDefault();switchTo(link.dataset.sheet)});
  $("backToTeacher").onclick=()=>{switchTo("teacher");$("displayLink").focus({preventScroll:true})};
  window.addEventListener("hashchange",()=>show(location.hash.slice(1)));
  $("overview").hidden=false;
  wall.onload=compact;
  show(location.hash.slice(1));
  wall.src="/wall#overview";
}
setupSheets();
let state, key="",busy=false,selectedJob=-1;
let sentKey="";
const feedbackKey=()=>JSON.stringify([ids(),$("draft").value.trim()]);
const recipients=()=>state.entries.filter(e=>ids().includes(e.id)).map(e=>e.student).join(", ");
const report=t=>$("status").textContent=t;
const ids=()=>Array.from(document.querySelectorAll("#entries input:checked"),e=>e.value);
async function api(path,payload){
 const r=await fetch("/api/teacher/"+path,{cache:"no-store",method:payload?"POST":"GET",
 headers:{"X-Teacher":"local","Content-Type":"application/json"},body:JSON.stringify(payload)});
 const d=await r.json();
 if(!r.ok)throw Error(typeof d.detail==="string"?d.detail:"Check your input.");
 return d;
}
const previewAudio=$("previewAudio");
Voice.add(previewAudio,()=>$("draft").value,"Preview aloud");
function buttons(){
 const n=ids().length;
 const sent=n && sentKey===feedbackKey();
 $("who").textContent=n?"Selected work: "+recipients():"Select student work to start a draft.";
 $("jump").hidden=!n;
 const item=n===1 && state.entries.find(e=>e.id===ids()[0]);
 $("editReading").hidden=!item?.photo || item.shared;
 $("editReading").disabled=busy;
 $("privacy").textContent=sent?"Feedback shared with "+recipients()+".":"Students only receive feedback you approve.";
 $("share").textContent=sent?"Shared":"Approve and share";
 $("share").classList.toggle("sent",Boolean(sent));
 $("privacy").classList.toggle("sent",Boolean(sent));
 document.querySelectorAll("#entries input").forEach(e=>e.disabled=busy);
 $("analysis").hidden=!$("private").textContent;
 $("ask").disabled=busy||!n;
 $("analyse").disabled=busy||!n;
 $("claw").hidden=$("clawHelp").hidden=!n;
 const supported=state?.entries.filter(e=>ids().includes(e.id)).every(e=>e.verified);
 $("claw").disabled=busy||!n||!state?.openclaw||!supported;
 $("clawHelp").textContent=!state?.openclaw?"OpenClaw is unavailable. Use Review selected work.":!supported?"Select only linear equations checked by SymPy to use OpenClaw.":"Private teaching idea and practice question. Only group counts are used.";
 $("draft").disabled=busy||!n;
 previewAudio.hidden=busy||!n||!$("draft").value.trim();
 if(previewAudio.hidden)Voice.stop();
 $("share").disabled=!!sent||busy||!n||!$("draft").value.trim();
 $("run").disabled=!!state?.simulation.active;
 $("stop").disabled=!state?.simulation.active;
}
let lastRoster="";
function renderRoster(browsers){
 const next=JSON.stringify(browsers);
 if(next===lastRoster)return;
 lastRoster=next;
 $("roster").hidden=!browsers.length;
 $("roster").replaceChildren(...browsers.map(({student,stage,questions})=>{
   const item=document.createElement("div");
   item.setAttribute("role","listitem");
   item.dataset.stage=stage;
   const name=document.createElement("strong");
   name.textContent=student;
   item.append(name,stage);
   if(questions)item.append(" · "+questions+(questions===1?" question":" questions"));
   return item;
 }));
}
function render(){
 const s=state, m=s.simulation;
 renderRoster(s.browsers||[]);
 $("workers").max=s.max_workers;
 if(+$("workers").value>s.max_workers)$("workers").value=s.max_workers;
 $("timings").textContent=m.total ? [m.workers+" workers", m.elapsed_s+" s elapsed", "Mean wait "+(m.mean_wait_s ?? "–")+" s", "Request p95 "+(m.p95_s ?? "–")+" s", m.mean_tps+" tokens/s on average"].join(" · ") : "";
 $("engine").textContent=s.device+" · Model: "+s.model;
 $("live").textContent=s.live+" live browser session"+(s.live===1?"":"s");
 $("progress").textContent=m.total?m.done+" of "+m.total+" complete":"";
 $("empty").hidden=!!s.entries.length;
 $("analyse").hidden=!s.entries.length;
 const next=JSON.stringify([s.generation,s.entries]);
 if(key!==next){
   const prev=ids();
   key=next;
   if(dialog.open && !busy && !s.entries.some(e=>e.id===dialog.dataset.id && !e.shared))dialog.close();
   $("entries").textContent="";
   for(const e of s.entries){
     const label=document.createElement("label"),check=document.createElement("input"),work=document.createElement("pre");
     check.type="checkbox";check.value=e.id;check.checked=prev.includes(e.id);
     check.onchange=()=>{$("draft").value="";$("private").textContent="";report("");buttons()};
     work.textContent=[e.problem,...e.working,e.hint?(e.verified?"SymPy check: ":"AI suggestion (unverified): ")+e.hint:""].join("\n");
     label.append(check," "+e.student);
     if(e.shared){
       const badge=document.createElement("span");
       badge.className="shared-mark";badge.textContent=e.received?"Received":"Approved";label.append(badge);
     }
     if(e.corrected)label.append(" · Transcription corrected");
     if(e.repeats?.length){
       const warning=document.createElement("div");
       warning.className="repeat-note";
       warning.textContent="Repeated step ("+e.repeats.join(", ")+"). Check the paper before sharing.";
       label.append(warning);
     }
     label.append(work);
     $("entries").append(label);
   }
   if(prev.length!==ids().length){$("draft").value="";$("private").textContent="";report("")}
 }
 $("summary").textContent=m.total+" simulated · "+m.waiting+" waiting · "+m.running+" in progress · "+m.done+" complete · "+m.failed+" failed · "+m.cancelled+" cancelled";
 while($("jobs").children.length>s.jobs.length)$("jobs").lastChild.remove();
 s.jobs.forEach((j,i)=>{
   const b=$("jobs").children[i]||document.createElement("button");
   if(!b.parentNode){$("jobs").append(b);b.onclick=()=>{selectedJob=i;detail()}}
   if(b.className!==j.status){b.textContent="S"+(i+1)+" "+j.status;b.className=j.status}
 });
 detail();buttons();
}
function detail(){
 Array.from($("jobs").children).forEach((b,i)=>b.setAttribute("aria-pressed",String(i===selectedJob)));
 const j=state.jobs[selectedJob];
 $("detail").textContent=j?[j.question,j.reply||j.status,j.seconds?"Queued "+j.wait_s+" s / Model request "+j.seconds+" s":""].join("\n"):"";
}
let revision=0;
async function poll(){
 const version=revision;
 try{
   const snapshot=await api("state");
   if(version===revision){state=snapshot;render()}
 }catch(e){report(e.message)}
 finally{setTimeout(poll,1300)}
}
const dialog=$("reading");
$("editReading").onclick=()=>{
 Voice.stop();
 const item=state.entries.find(e=>e.id===ids()[0]);
 dialog.dataset.id=item.id;
 $("readingStudent").textContent=item.student;
 $("question").value=item.problem;
 $("lines").value=item.working.join("\n");
 $("readingError").textContent="";
 dialog.showModal();
};
function clearReading(){
 $("correction").reset();
 delete dialog.dataset.id;
 $("readingStudent").textContent=$("readingError").textContent="";
}
dialog.onclose=clearReading;
dialog.oncancel=e=>{if(busy)e.preventDefault()};
$("cancelReading").onclick=()=>dialog.close();
$("correction").onsubmit=async event=>{
 event.preventDefault();
 if(busy)return;
 const id=dialog.dataset.id;
 const working=$("lines").value.split("\n").map(s=>s.trim()).filter(Boolean);
 if(!working.length||working.length>12||working.some(s=>s.length>150)){
   $("readingError").textContent="Enter 1 to 12 steps of up to 150 characters each.";
   return;
 }
 busy=true;buttons();
 $("cancelReading").disabled=$("saveReading").disabled=true;
 try{
   const saved=await api("transcription",{id,problem:$("question").value,working});
   dialog.close();
   $("draft").value=$("private").textContent="";
   const latest=await api("state");
   revision++;
   state=latest;render();
   for(const box of document.querySelectorAll("#entries input"))box.checked=box.value===saved.id;
   const item=state.entries.find(e=>e.id===saved.id);
   report(!item?"Work has changed. Select the latest submission.":item.verified?
     "SymPy rechecked the corrected equations. Nothing has been shared.":
     "Transcription saved. Check the maths manually before sharing.");
 }catch(e){
   if(dialog.open)$("readingError").textContent=e.message;
   else report(e.message);
 }finally{
   busy=false;buttons();
   $("cancelReading").disabled=$("saveReading").disabled=false;
 }
};
$("draft").oninput=()=>{Voice.stop();report("");buttons()};
async function review(share,summary=false,claw=false){
 const selected=ids(), body={ids:selected};
 const draftKey=feedbackKey(),names=recipients();
 if(share)body.text=$("draft").value;
 if(summary&&!claw)body.summary=true;
 busy=true;buttons();report(share?"Sharing…":claw?"OpenClaw is preparing a private teaching idea…":"Drafting locally…");
 try{
  const r=await api(share?"approve":claw?"teaching-note":"draft",body);
  if(share){sentKey=draftKey;report("Feedback shared with "+names+".")}
  else if(JSON.stringify(selected)===JSON.stringify(ids())){
    if(summary){$("private").textContent=claw?"OpenClaw · Check before use\n"+r.text:r.text;report("Teacher only. This analysis stays private.")}
    else{$("draft").value=r.text;report(r.source==="sympy"?"SymPy checked the equations. Review the transcription before sharing.":r.checked?"Rule-based distribution hint. Review before sharing.":"Private AI draft. Review before sharing.")}
  }else report("Selection changed. Request a new draft.");
 }catch(e){report(e.message)}
 finally{busy=false;buttons()}
}
$("claw").onclick=()=>review(false,true,true);
$("ask").onclick=()=>review(false);
$("analyse").onclick=()=>review(false,true);
$("share").onclick=()=>review(true);
for(const name of ["run","stop","reset"])$(name).onclick=async()=>{
 Voice.stop();
 if(name==="reset"&&!confirm("Clear submissions and shared feedback, and stop the simulation?"))return;
 try{
   const r=await api(name==="run"?"simulate":name,name==="run"?{count:+$("count").value,workers:+$("workers").value}:{});
   if(name!=="stop")selectedJob=-1;
   if(name==="reset"){$("draft").value="";$("private").textContent=""}
   report(r.workers?"Simulation started with "+r.workers+" parallel request(s).":name==="stop"?"Stopped.":"Class work cleared.");
 }catch(e){report(e.message)}
};
async function showPreviousWork(){
 const records=await api("previous-work");
 if(!records.length)return;
 $("previousTitle").textContent="Previous work · "+records.length+" submissions · read only";
 for(const entry of records){
   const item=document.createElement("details");
   const heading=document.createElement("summary");
   const status=entry.received?"Approved and received":entry.shared?"Approved":"Submitted";
   heading.textContent=entry.student+" · "+status+(entry.corrected?" · Transcription corrected":"");
   const lines=document.createElement("pre");
   lines.textContent=[entry.problem,...entry.working,
     entry.hint?(entry.verified?"SymPy check: ":"AI suggestion (unverified): ")+entry.hint:""].join("\n");
   item.append(heading,lines);
   $("previousRecords").append(item);
 }
 $("previousWork").hidden=false;
}
showPreviousWork().catch(()=>report("Previous work could not be loaded."));
buttons();poll();
