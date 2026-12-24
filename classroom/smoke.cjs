// Run on an isolated, empty local demo only.
const {chromium}=require("playwright"), assert=require("node:assert/strict");
(async()=>{
 const base=process.env.DEMO_TEST_URL||"http://127.0.0.1:8000", browser=await chromium.launch({channel:process.env.DEMO_BROWSER||"msedge",headless:true});
 try{
 const [t,a,b]=await Promise.all([1,2,3].map(()=>browser.newPage()));
 const errors=[];
 for(const page of [t,a,b])page.on("pageerror",e=>errors.push(String(e)));
 await t.goto(base+"/teacher");
 await t.waitForSelector("#live:not(:empty)");
 assert.equal(await t.isVisible("#empty"),true);
 await Promise.all([a,b].map(p=>p.goto(base+"/m")));
 await a.click('[data-tab="grade"]');
 await a.click("summary");
 await a.fill("#work","2(x + 3) = 14\n2x + 3 = 14\n2x = 11");
 await a.click("#submitWork");
 await t.check("#entries input");
 await t.click("#analyse");
 await t.waitForSelector("#private:not(:empty)",{timeout:90000});
 assert.equal(await t.inputValue("#draft"),"");
 console.log("Private analysis OK");
 await t.click("#ask");
 await t.waitForFunction(()=>document.querySelector("#draft").value.length>0,null,{timeout:90000});
 console.log("Draft:",(await t.inputValue("#draft")).slice(0,190));
 assert.match(await t.inputValue("#draft"),/term \+3/);
 assert.equal(await a.isVisible("#inbox"),false);
 await t.fill("#draft","Try using two sets of three cubes.");
 await t.click("#share");
 await a.waitForSelector("#inbox",{timeout:8000});
 assert.match(await a.innerText("#inbox"),/two sets/);
 assert.equal(await b.isVisible("#inbox"),false);
 console.log("Private draft and targeted delivery OK");
 await t.click("#simulator summary");await t.fill("#count","2");await t.click("#run");
 await t.waitForFunction(()=>document.querySelectorAll("#jobs .done").length===2,null,{timeout:90000});
 console.log(await t.innerText("#summary"),await t.innerText("#engine"));
 await b.fill("#q","Why is the sky blue?");await b.click("#send");
 // Queued and thinking states also use .meta. Wait for the finished answer.
 const listen=await b.waitForSelector("#chat .voice-controls button",{timeout:60000});
 assert.equal(await b.locator("html").getAttribute("lang"),"en-GB");
 const [speech]=await Promise.all([
   b.waitForResponse(r=>new URL(r.url()).pathname==="/api/speech"),
   listen.click()
 ]);
 assert.equal(speech.status(),200);
 assert.equal(speech.headers()["content-language"],"en-GB");
 assert.equal(speech.headers()["content-type"],"audio/wav");
 await b.waitForFunction(()=>document.querySelector("#chat .voice-controls [role=status]").textContent==="Playing");
 await listen.click();
 console.log("British English playback started and stopped OK");
 console.log((await b.innerText("#chat")).slice(-180));
 assert.deepEqual(errors,[]);
 t.once("dialog",d=>d.accept());await t.click("#reset");
 await a.waitForSelector("#inbox",{state:"hidden",timeout:7000});
 console.log("Reset OK");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
