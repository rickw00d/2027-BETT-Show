// Never target a live booth. Use a disposable server with dummy Wi-Fi details.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createInterface}=require('node:readline');

(async()=>{
 const server=spawn('.venv/bin/python',['-c',`
import socket,uvicorn
sock=socket.socket()
sock.bind(("127.0.0.1",0))
print(sock.getsockname()[1],flush=True)
uvicorn.Server(uvicorn.Config("app.main:app",lifespan="off",log_level="warning")).run(sockets=[sock])
`],{stdio:['ignore','pipe','inherit'],env:{...process.env,BOOTH_WIFI_SSID:'Demo classroom',BOOTH_WIFI_PASSWORD:'test-data-only',BOOTH_WIFI_URL:'http://10.42.0.1:8001'}});
 let browser;
 try{
 const lines=createInterface({input:server.stdout});
 const port=(await lines[Symbol.asyncIterator]().next()).value;
 const url='http://127.0.0.1:'+port;
 browser=await chromium.launch({args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
 for(let i=0;i<60;i++){
   try{if((await fetch(url+'/api/info')).ok)break}catch{}
   await new Promise(r=>setTimeout(r,100));
 }
 const errors=[];
 const [t,a,b]=await Promise.all([1440,390,320].map(async width=>{
   const p=await browser.newPage({viewport:{width,height:900}});
   p.setDefaultTimeout(8000);
   p.on('pageerror',e=>{errors.push(e.message); console.error(e.message)});
   return p;
 }));
 await Promise.all([t.goto(url+'/teacher'),a.goto(url+'/m'),b.goto(url+'/m')]);
 const wall=t.frameLocator('#classWall');
 await wall.locator('#joinHotspot').waitFor();
 await wall.locator('#connected').getByText('2',{exact:true}).waitFor();
 for(const p of [a,b]){
   await p.click('#workTab');
   await p.click('summary');
   await p.fill('#work',p===a?'2x + 6 = 14\n2x = 20':'3x = 12\nx = 4');
   await p.click('#submitWork');
   await p.getByText('Submitted for teacher review.').waitFor();
 }
 await wall.locator('#submitted').getByText('2',{exact:true}).waitFor();
 const tag=await a.locator('#studentId').innerText();
 await t.locator('#entries label').filter({hasText:tag}).locator('input').check();
 await t.fill('#draft','Subtract six from both sides.');
 fs.mkdirSync('../outputs/sync',{recursive:true});
 await t.screenshot({path:'../outputs/sync/teacher.png'});
 for(const width of [320,390,680,720,820,1024,1280,1440]){
   await t.setViewportSize({width,height:900});
   await t.waitForTimeout(90);
   const measure=()=>[innerWidth,document.documentElement.scrollWidth,innerHeight,document.documentElement.scrollHeight];
   const outer=await t.evaluate(measure),inner=await t.frame({url:/\/wall#overview$/}).evaluate(measure);
   assert.ok(inner[0]>0);
   console.log(width,outer,inner);
   assert.equal(outer[0],outer[1]);
   assert.equal(inner[0],inner[1]);
   assert.ok(inner[3]<=inner[2]+1);
 }
 await t.click('#displayLink');
 await t.locator('#backToTeacher').waitFor();
 assert.equal(await t.locator('#draft').isVisible(),false);
 assert.equal(await t.locator('#roster').isVisible(),false);
 assert.ok(!(await wall.locator('body').innerText()).includes(tag));
 await t.screenshot({path:'../outputs/sync/display.png'});
 await t.click('#backToTeacher');
 assert.equal(await t.inputValue('#draft'),'Subtract six from both sides.');
 assert.equal(await a.locator('#inbox').isVisible(),false);
 assert.equal(await b.locator('#inbox').isVisible(),false);
 await t.click('#share');
 await a.locator('#inbox').getByText('Subtract six from both sides.').waitFor();
 await wall.locator('#received').getByText('1',{exact:true}).waitFor();
 await t.locator('#roster [data-stage=Received]').filter({hasText:tag}).waitFor();
 assert.equal(await b.locator('#inbox').isVisible(),false);
 assert.equal(await wall.locator('#approved').textContent(),'1');
 await t.click('#studentLink');
 const student=t.frameLocator('#studentSheet');
 await student.locator('#q').fill('Keep this question');
 await t.click('#cameraLink');
 const camera=t.frameLocator('#cameraSheet');
 await camera.locator("video").waitFor({state:"attached"});
 await t.frame({url:/\/station$/}).waitForFunction(()=>document.querySelector("video")?.videoWidth>0,null,{timeout:8000});
 await t.click('#teacherLink');
 await t.frame({url:/\/station$/}).waitForFunction(()=>!document.querySelector('video').srcObject);
 await t.click('#studentLink');
 assert.equal(await student.locator('#q').inputValue(),'Keep this question');
 await t.click('#teacherLink');
 assert.equal(t.context().pages().length,1);
 const noCamera=await browser.newPage();
 await noCamera.addInitScript(()=>{
   Object.defineProperty(navigator.mediaDevices,"getUserMedia",{value:()=>new Promise(()=>{})});
 });
 await noCamera.goto(url+"/station");
 await noCamera.locator("#retryCamera").waitFor({state:"visible",timeout:9500});
 assert.match(await noCamera.locator("#cameraStatus").innerText(),/Waiting for camera access/);
 await noCamera.close();
 assert.deepEqual(errors,[]);
 console.log('PASS: sheet switch, simulated camera release, student draft, selected delivery, private view, live counts, draft, layouts');
 }finally{if(browser)await browser.close();server.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
