(()=>{
  const box=document.querySelector('#inbox'), submit=document.querySelector('#submitWork');
  box.style.cssText="padding:12px 20px;background:var(--tint);color:var(--accent);white-space:pre-wrap;overflow-wrap:anywhere;max-height:30vh;overflow:auto";
  async function post(url,body){
    const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:sid,...body})});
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
  async function poll(){
    try{
      const recipient=sid;
      const {text,lang="en"}=await post('/api/inbox',{});
      if(recipient!==sid)return;
      box.hidden=!text;
      const message=text?"From your teacher\n"+text:"";
      if((box.firstChild?.textContent || "")!==message || box.dataset.voice!==lang){
        box.dataset.voice=lang;
        box.lang=lang==="auto"?"":lang;
        box.dir="auto";
        Voice.clear(box);
        box.textContent=message;
        if(text)Voice.add(box,()=>text,lang,"Listen to feedback");
      }
    }catch{Voice.clear(box);box.hidden=true}
    finally{setTimeout(poll,2000)}
  }
  poll();
})();
