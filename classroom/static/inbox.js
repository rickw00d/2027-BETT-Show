(()=>{
  const box=document.querySelector('#inbox'), submit=document.querySelector('#submitWork');
  box.style.cssText="padding:12px 20px;background:var(--tint);color:var(--accent);white-space:pre-wrap;overflow-wrap:anywhere;max-height:45vh;overflow:auto";
  async function post(url,body,signal){
    const r=await fetch(url,{signal,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:sid,...body})});
    const data=await r.json();
    if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Enter your question and working on separate lines.");
    return data;
  }
  if(submit)submit.onclick=async()=>{
    const photo=document.querySelector("#photo"),preview=document.querySelector("#preview");
    submit.disabled=photo.disabled=true;
    const result=document.querySelector('#result');
    Voice.clear(result);
    try{
      await post('/api/submit',{work:document.querySelector('#work').value});
      if(preview.src)URL.revokeObjectURL(preview.src);
      preview.removeAttribute("src");preview.style.display="none";
      result.textContent="Submitted for teacher review.";
      submit.closest("details").open=false;
    }catch(e){result.textContent=e.message}
    finally{submit.disabled=photo.disabled=false;result.scrollIntoView({block:"nearest"})}
  };
  const language=document.getElementById("lang");
  let shown=null;
  function display(recipient,text,source){
    const target=language.value;
    Voice.clear(box);
    box.replaceChildren();
    box.hidden=!text;
    shown={recipient,text,source,target};
    if(!text)return;
    const original=document.createElement("div"), translated=document.createElement("div");
    original.dir="auto";
    original.textContent=text;
    translated.dir="auto";
    translated.lang=target;
    const heading=document.createElement("strong");
    heading.textContent="From your teacher";
    box.append(heading,original);
    box.scrollTop=0;
    let reading;
    async function prepare(signal){
      if(reading)return reading;
      const result=await post("/api/inbox",{target,original:text},signal);
      if(signal.aborted || recipient!==sid || target!==language.value || !box.contains(original))
        throw Error("Feedback changed.");
      if(result.lang!==target || !result.text)throw Error("Translation unavailable.");
      reading=result.text;
      if(reading!==text){
        const details=document.createElement("details"),summary=document.createElement("summary");
        summary.textContent="Original teacher feedback";
        details.append(summary,original);
        heading.textContent="AI translation · "+language.selectedOptions[0].textContent;
        translated.textContent=reading;
        heading.after(translated);
        caption.replaceWith(details);
        box.scrollTop=0;
      }
      return reading;
    }
    Voice.add(box,prepare,target,"Listen to feedback");
    const caption=document.createElement("small");
    caption.textContent="Playback in "+language.selectedOptions[0].textContent;
    box.append(caption,translated);
  }
  language.addEventListener("change",()=>{
    Voice.stop();
    if(shown?.recipient===sid)display(sid,shown.text,shown.source);
  });
  async function poll(){
    try{
      const recipient=sid;
      const {text,lang}=await post('/api/inbox',{});
      if(recipient!==sid)return;
      if(shown?.recipient!==sid || shown.text!==text || shown.source!==lang || shown.target!==language.value)
        display(recipient,text,lang);
    }catch{Voice.clear(box);box.replaceChildren();box.hidden=true;shown=null}
    finally{setTimeout(poll,2000)}
  }
  poll();
})();
