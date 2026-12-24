const {chromium}=require("playwright"),assert=require("node:assert/strict"),fs=require("node:fs");
(async()=>{
 const dir="../outputs/student/";fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({channel:process.env.DEMO_BROWSER||"msedge",headless:true});
 try{
 const p=await browser.newPage(), errors=[],routes=[],questions=[];
 p.on("pageerror",e=>errors.push(String(e)));
 await p.route("**/api/**",r=>{
  const path=new URL(r.request().url()).pathname;
  if(path==="/api/tutor"){
    questions.push(r.request().postDataJSON());
    return r.fulfill({contentType:"text/event-stream",body:'event: token\ndata: {"text":"Hint"}\n\nevent: done\ndata: {}\n\n'});
  }
  if(path==="/api/grade"){
    const teacher=r.request().postDataJSON().send_to_teacher;routes.push(teacher);
    return r.fulfill({json:teacher?{pending:true}:{seconds:2,result:{readable:true,problem:"3x + 7 = 22",steps:[{text:"3x = 15",ok:true}],final_answer_correct:true}}});
  }
  return r.fulfill({json:{text:"",pending:true}});
 });
 await p.goto((process.env.DEMO_TEST_URL||"http://127.0.0.1:8000")+"/m");p.setDefaultTimeout(5000);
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
 await p.click("#askTab");
 const first=await p.locator(".chips button").allTextContents();
 await p.reload();
 const second=await p.locator(".chips button").allTextContents();
 assert(!second.some(text=>first.includes(text)));
 await p.click("#moreQuestions");
 assert(!(await p.locator(".chips button").allTextContents()).some(text=>second.includes(text)));
 assert.equal(questions.length,0);
 assert.equal(await p.locator("#lang").count(),0);
 await p.fill("#q","Keep my draft");
 const seen=new Set();
 for(const level of ["primary","secondary","sixth"]){
   await p.selectOption("#level",level);
   for(const width of [320,390,820,1440])await snap(width,"");
   for(let i=0;i<4;i++){
     if(i)await p.click("#moreQuestions");
     const examples=await p.locator(".chips button").allTextContents();
     assert.equal(examples.length,4);
     const text=examples[i];
     assert(text && !seen.has(text));seen.add(text);
     assert.equal(questions.length,seen.size-1);
     await p.locator(".chips button").nth(i).click();
     await p.waitForSelector("#send:enabled");
     const body=questions.at(-1);
     assert.equal(body.messages.at(-1).content,text);
     assert.equal(body.level,level);assert.equal(body.lang,undefined);
     assert.equal(await p.inputValue("#q"),"Keep my draft");
     assert.equal(await p.locator(".msg.user").count(),seen.size);
   }
 }
 assert.equal(questions.length,12);
 await p.evaluate(()=>Object.keys(localStorage).filter(key=>key.startsWith("bett.questions.")).forEach(key=>localStorage.removeItem(key)));
 await p.reload();
 const count=await p.evaluate(()=>{
   const unique=new Set(Array.from(document.querySelectorAll(".chips button"), b=>b.textContent));
   for(const level of ["primary","secondary","sixth"]){
     const initial=document.querySelector("#level").value===level ? 1 : 0;
     for(let i=initial;i<120;i++){
       const cards=nextQuestions(level);
       if(cards.length!==4 || cards.some(q=>!q.endsWith("?") || q.includes("#") || q.includes("undefined")))throw Error(cards);
       cards.forEach(q=>unique.add(q));
     }
   }
   return unique.size;
 });
 assert.equal(count,1440);
 console.log("1,440 unique prompts, 12 example submissions, level switching, language and draft retention passed");
 assert.deepEqual(errors,[]);console.log("8 viewport checks, keyboard tabs, photo routing, typed submission passed");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
