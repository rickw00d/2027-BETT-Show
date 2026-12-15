const $=id=>document.getElementById(id);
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
function buttons(){
 const n=ids().length;
 const sent=n && sentKey===feedbackKey();
 $("who").textContent=n?"Selected work: "+recipients():"Select student work to start a draft.";
 $("jump").hidden=!n;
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
 $("share").disabled=!!sent||busy||!n||!$("draft").value.trim();
 $("run").disabled=!!state?.simulation.active;
 $("stop").disabled=!state?.simulation.active;
}
function render(){
 const s=state, m=s.simulation;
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
   $("entries").textContent="";
   for(const e of s.entries){
     const label=document.createElement("label"),check=document.createElement("input"),work=document.createElement("pre");
     check.type="checkbox";check.value=e.id;check.checked=prev.includes(e.id);
     check.onchange=()=>{$("draft").value="";$("private").textContent="";report("");buttons()};
     work.textContent=[e.problem,...e.working,e.hint?(e.verified?"SymPy check: ":"AI suggestion (unverified): ")+e.hint:""].join("\n");
     label.append(check," "+e.student);
     if(e.shared){
       const badge=document.createElement("span");
       badge.className="shared-mark";badge.textContent="Shared";label.append(badge);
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
async function poll(){
 try{state=await api("state");render()}catch(e){report(e.message)}
 finally{setTimeout(poll,1300)}
}
$("draft").oninput=()=>{report("");buttons()};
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
 if(name==="reset"&&!confirm("Clear submissions and shared feedback, and stop the simulation?"))return;
 try{
   const r=await api(name==="run"?"simulate":name,name==="run"?{count:+$("count").value,workers:+$("workers").value}:{});
   if(name!=="stop")selectedJob=-1;
   if(name==="reset"){$("draft").value="";$("private").textContent=""}
   report(r.workers?"Simulation started with "+r.workers+" parallel request(s).":name==="stop"?"Stopped.":"Class work cleared.");
 }catch(e){report(e.message)}
};
buttons();poll();
