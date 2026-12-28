// Run against disposable loopback services. The simulated HTTPS host never leaves this computer.
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const assert=require('node:assert/strict');
const {chromium}=require('playwright');

(async()=>{
 const server=spawn('.venv/bin/python',['-c',`
import httpx, socket, uvicorn, secrets
from app.main import app
from deploy.internet import gateway
host="class.example.org"
remote=gateway(host,b"isolated-test-only-teacher-credential",b"temporary-invite",httpx.ASGITransport(app=app))
async def demo(scope, receive, send):
    headers=dict(scope["headers"])
    headers[b"host"]=host.encode()
    headers[b"x-forwarded-proto"]=b"https"
    headers[b"cf-connecting-ip"]=b"192.0.2.1"
    scope["headers"]=list(headers.items())
    await remote(scope,receive,send)
sock=socket.socket()
sock.bind(("127.0.0.1",0))
print(sock.getsockname()[1],flush=True)
uvicorn.Server(uvicorn.Config(demo,lifespan="off",log_level="warning")).run(sockets=[sock])
`],{stdio:['ignore','pipe','inherit']});
 let browser;
 try{
  const lines=createInterface({input:server.stdout});
  const port=(await lines[Symbol.asyncIterator]().next()).value;
  const url='http://127.0.0.1:'+port, origin='https://class.example.org';
  browser=await chromium.launch();
  for(let i=0;i<60;i++){
    try{if((await fetch(url+'/teacher')).ok)break}catch{}
    await new Promise(r=>setTimeout(r,100));
  }
  const errors=[];
  async function page(width){
    const p=await browser.newPage({viewport:{width,height:880}});
    p.setDefaultTimeout(8000);
    p.on('pageerror',e=>errors.push(e.message));
    await p.route('**/*',async route=>{
      const req=route.request(), u=new URL(req.url());
      if(u.origin!==origin)return route.abort();
      try{
        const headers=await req.allHeaders();
        const response=await route.fetch({url:url+u.pathname+u.search,headers,maxRedirects:0});
        await route.fulfill({response});
      }catch{await route.abort().catch(()=>{})}
    });
    return p;
  }
  const pupil=await page(390);
  await pupil.goto(origin+'/m#code=temporary-invite');
  await pupil.locator('#workTab').waitFor();
  assert.equal(pupil.url(),origin+'/m');
  const teacher=await page(1440);
  await teacher.goto(origin+'/teacher');
  await teacher.click('#manual');
  await teacher.fill('#code',"isolated-test-only-teacher-credential");
  await teacher.click('form .primary');
  await teacher.locator('#teacherLink').waitFor();
  const wall=teacher.frameLocator('#classWall');
  await wall.locator('#studentQr').waitFor();
  await teacher.click('#settingsLink');
  const settings=teacher.frameLocator('#settingsSheet');
  const pin=settings.locator('[data-pin=student]');
  await pin.locator('button.primary').click();
  await pin.locator('output').filter({hasText:/^\d{6}$/}).waitFor();
  assert.equal(await settings.locator('[data-pin=teacher]').isVisible(),false);
  const guest=await page(360);
  await guest.goto(origin+'/m');
  await guest.fill('#code',await pin.locator('output').innerText());
  await guest.click('form .primary');
  await guest.locator('#workTab').waitFor();
  await teacher.click('#studentLink');
  await teacher.frameLocator('#studentSheet').locator('#workTab').waitFor();
  await teacher.click('#displayLink');
  await wall.locator('.chart').waitFor();
  await teacher.click('#backToTeacher');
  assert.equal(teacher.context().pages().length,1);
  assert.deepEqual(errors,[]);
  console.log('PASS: invitation auto-join, teacher sign-in, student PIN, authenticated sheets');
 }finally{if(browser)await browser.close();server.kill()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
