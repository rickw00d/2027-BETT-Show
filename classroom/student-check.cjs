const {chromium}=require("playwright"),assert=require("node:assert/strict"),fs=require("node:fs");
(async()=>{
 const dir="../outputs/student/";fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({channel:"msedge",headless:true});
 try{
 const p=await browser.newPage(), errors=[],routes=[];
 p.on("pageerror",e=>errors.push(String(e)));
 await p.route("**/api/**",r=>{
  const path=new URL(r.request().url()).pathname;
  if(path==="/api/grade"){
    const teacher=r.request().postDataJSON().send_to_teacher;routes.push(teacher);
    return r.fulfill({json:teacher?{pending:true}:{seconds:2,result:{readable:true,problem:"3x + 7 = 22",steps:[{text:"3x = 15",ok:true}],final_answer_correct:true}}});
  }
  return r.fulfill({json:{text:"",pending:true}});
 });
 await p.goto("http://127.0.0.1:8000/m");p.setDefaultTimeout(5000);
 async function snap(w,n){
  await p.setViewportSize({width:w,height:w<500?844:830});
  await p.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode()));scrollTo(0,0)});
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),w);
  if(n)await p.screenshot({path:dir+n+".png",fullPage:true});
 }
 await snap(1440,"tutor");await snap(390,"mobile");await snap(320,"");await snap(820,"");await snap(1024,"");
 await p.focus("#askTab");await p.keyboard.press("ArrowRight");assert(await p.isVisible("#grade"));
 await snap(1440,"work");await snap(390,"mobile-work");await snap(320,"");
 await p.setInputFiles("#photo","static/workbook.png");await p.waitForSelector(".verdict");
 await p.check("#reviewMode");await p.setInputFiles("#photo","static/workbook.png");await p.waitForFunction(()=>document.querySelector("#result").textContent.startsWith("Submitted"));
 assert.deepEqual(routes,[false,true]);
 await p.click("summary");await p.fill("#work","3x = 15\nx = 5");await p.click("#submitWork");await p.waitForSelector("#preview",{state:"hidden"});
 assert.deepEqual(errors,[]);console.log("8 viewport checks, keyboard tabs, photo routing, typed submission passed");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
