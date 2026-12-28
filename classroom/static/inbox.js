(()=>{
  const box=document.querySelector('#inbox'), submit=document.querySelector('#submitWork');
  box.style.cssText="padding:12px 20px;background:var(--tint);color:var(--accent);white-space:pre-wrap;overflow-wrap:anywhere;max-height:45vh;overflow:auto";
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
  const tag=document.getElementById("studentId"), stage=document.getElementById("myStage");
  if(tag)tag.textContent="Student "+sid.slice(-5);
  let shown=null;
  function display(recipient,text){
    Voice.clear(box);
    box.replaceChildren();
    box.hidden=!text;
    shown={recipient,text};
    if(!text)return;
    const message=document.createElement("div");
    message.dir="auto";
    message.textContent=text;
    const heading=document.createElement("strong");
    heading.textContent="From your teacher";
    box.append(heading,message);
    box.scrollTop=0;
    Voice.add(box,()=>text,"Listen to feedback");
  }
  async function poll(){
    try{
      if(window.frameElement?.hidden)return;
      const recipient=sid;
      const ack=shown?.recipient===recipient ? shown.receipt : null;
      const {text,receipt,stage:status}=await post('/api/inbox',{sync:true,received:ack});
      if(recipient!==sid || window.frameElement?.hidden)return;
      if(shown?.recipient!==recipient || shown.text!==text || shown.receipt!==receipt){
        display(recipient,text);
        shown.receipt=receipt;
        if(receipt && text){
          // Confirm only after rendering. The next poll retries a lost acknowledgement.
          await post('/api/inbox',{sync:true,received:receipt}).catch(()=>{});
        }
      }
      if(stage)stage.textContent=text?"Feedback received":status==="Submitted"?"Awaiting teacher review":"Connected";
    }catch{if(stage)stage.textContent="Reconnecting…";Voice.clear(box);box.replaceChildren();box.hidden=true;shown=null}
    finally{setTimeout(poll,2000)}
  }
  poll();
})();
