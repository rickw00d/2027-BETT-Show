const {chromium}=require("playwright"),fs=require("node:fs"),assert=require("node:assert/strict");
(async()=>{
 const dir="../outputs/review/";fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({channel:process.env.DEMO_BROWSER||"msedge",headless:true});
 try{
 const p=await browser.newPage(), logs=[];
 p.on("pageerror",e=>{throw e});
 let data={live:0,entries:[],jobs:[],simulation:{total:0,waiting:0,running:0,done:0,failed:0,cancelled:0},generation:0,device:"Demo laptop",model:"qwen2.5vl:7b"};
 await p.route("**/api/teacher/state",r=>r.fulfill({json:data}));
 await p.route("**/api/teacher/draft",r=>r.fulfill({json:{text:"Try drawing two groups of three cubes. What happens to the 3 when you expand the brackets?"}}));
 await p.route("**/api/teacher/approve",r=>r.fulfill({json:{sent:1}}));
 await p.goto((process.env.DEMO_TEST_URL||"http://127.0.0.1:8000")+"/teacher");await p.waitForSelector("#live:not(:empty)");
 await p.evaluate(()=>document.fonts.ready);
 async function snap(w,n){
  await p.setViewportSize({width:w,height:w>900?880:844});
  await p.evaluate(async()=>{await Promise.all(Array.from(document.images,i=>i.decode()));await document.fonts.ready;scrollTo(0,0)});
  const d=await p.evaluate(()=>({width:innerWidth,content:document.documentElement.scrollWidth,inter:document.fonts.check("17px Inter"),actions:[...document.querySelectorAll("button,nav a")].filter(e=>e.offsetHeight).map(e=>e.offsetHeight)}));
  logs.push({n,...d});assert(d.inter);assert.equal(d.width,d.content);
  if(n)await p.screenshot({path:dir+n+".png",fullPage:true});
 }
 await snap(1440,"empty");await snap(390,"mobile");await snap(320,"");
 await p.keyboard.press("Tab");await snap(1280,"focus");await p.keyboard.press("Tab");
 data.live=2;data.entries=[{id:"1",student:"Student A",problem:"2(x + 3) = 14",working:["2x + 3 = 14","2x = 11","x = 5.5"]},{id:"2",student:"Student B",problem:"3(y − 4) = 15",working:["3y − 12 = 15","3y = 27"]}];
 await p.check("#entries input:first-of-type >> nth=0");await p.click("#ask");await p.waitForFunction(()=>document.querySelector("#draft").value.length>0);
 await snap(1440,"review");await snap(390,"phone-work");await snap(320,"");await snap(1024,"");await snap(820,"");
 await p.click("#share");await p.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("Feedback shared"));
 assert(await p.isDisabled("#share"));assert.match(await p.innerText("#privacy"),/shared with Student A/);
 await p.click("summary");data.jobs=Array.from({length:28},(_,i)=>({status:i<5?"done":"waiting"}));data.simulation={...data.simulation,total:28,done:5,waiting:23};await p.waitForSelector("#jobs button");
 await snap(1280,"simulation");await snap(320,"");
 console.log(JSON.stringify(logs.map(o=>[o.n,o.width,o.content,Math.min(...o.actions)])));
 fs.writeFileSync(dir+"checks.json",JSON.stringify(logs,null,2));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
