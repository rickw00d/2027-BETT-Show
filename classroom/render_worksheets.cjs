// Generate synthetic pen strokes, paper, lighting and sensor noise directly on canvas.
const {chromium}=require("playwright");
const fs=require("node:fs");
const rows=JSON.parse(fs.readFileSync(0,"utf8"));
function draw(row) {
 let seed=row.seed;
 const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
 const jitter=n=>(2*rand()-1)*n;
 const W=960,H=720, canvas=document.createElement('canvas');
 canvas.width=W;canvas.height=H;
 const ctx=canvas.getContext('2d',{willReadFrequently:true});
 const pen=+row.writer.slice(1);
 const strokes={
  0:'M15 1 C-2 -3 -7 44 11 40 C26 40 31 0 14 1',
  1:pen%2?'M2 11 L14 1 Q12 19 12 40':'M4 9 L14 1 L13 40 M4 40 L22 40',
  2:'M1 10 C4 -5 26 -2 23 10 Q22 19 0 39 Q9 38 25 39',
  3:'M2 6 C17 -5 34 4 11 18 C33 13 25 49 1 37',
  4:'M15 0 L0 26 L26 25 M19 9 L18 41',
  5:'M23 1 L4 2 L3 17 C28 4 32 47 2 38',
  6:'M21 1 Q0 7 2 30 C4 48 28 41 23 24 C18 13 7 20 2 26',
  7:'M0 1 L25 0 Q10 26 9 40'+(pen%2?' M6 20 L21 19':''),
  8:'M14 19 C-16 4 18 -8 22 6 C26 17 -2 21 1 34 C5 47 38 37 14 19',
  9:'M23 12 C21 -6 1 -1 1 14 C2 30 20 22 23 11 Q22 25 15 40',
  x:'M1 14 Q7 17 22 40 M23 13 Q14 21 1 40',
  '+':'M0 24 L26 24 M13 11 L13 37',
  '=':'M0 18 L29 17 M1 31 L29 30',
  '(':'M17 -4 Q-5 15 14 47', ')':'M5 -4 Q27 20 3 47'
 };
 ctx.fillStyle='#73543a';ctx.fillRect(0,0,W,H);
 for(let i=0;i<300;i++){
   ctx.fillStyle='rgba(44,22,10,'+(rand()*.15)+')';ctx.fillRect(0,rand()*H,W,rand()*4);
 }
 ctx.translate(W/2,H/2);ctx.rotate(jitter(.085));ctx.transform(1,jitter(.017),jitter(.04),1,0,0);
 ctx.translate(-W/2,-H/2);ctx.fillStyle='#f7f5ec';ctx.fillRect(24,-120,W-48,H+240);
 ctx.fillStyle='#88aac075';
 for(let y=13;y<H+80;y+=70) ctx.fillRect(24,y,W-48,1.8);
 ctx.fillStyle='#df837b88';ctx.fillRect(107,-80,2,H+160);
 ctx.lineJoin='round';ctx.lineCap='round';
 const ink=['#243a71','#262836','#14295d','#323034'][pen%4];
 const width=2.1+(pen%5)*.32;
 const lines=row.lines.split(' | '), x0=148+jitter(20);
 const hand=.97+pen*.022;
 function write(word,x,y,scale){
   for(const ch of word){
     if(ch===' '){x+=14*scale; continue}
     ctx.save();ctx.translate(x+jitter(2),y+jitter(4));ctx.rotate(jitter(.095));
     ctx.scale(scale*hand*(1+jitter(.075)),scale*(1+jitter(.07)));
     ctx.transform(1,0,.12-pen*.028+jitter(.03),1,0,0);
     ctx.strokeStyle=ink;ctx.lineWidth=width+jitter(.3);
     const path=strokes[ch].replace(/-?\d+/g,v=>(Number(v)+jitter(1.1)).toFixed(2));
     ctx.stroke(new Path2D(path));ctx.restore();
     x+=((ch==='('?22:ch===')'?24:34)*hand+jitter(2))*scale;
   }
   return x;
 }
 const y0=lines.length===4?155:225;
 const ends=lines.map((s,i)=>write(s,x0+jitter(13),y0+i*140,1.33));
 const start=Math.floor(rand()*lines.length);
 for(let j=0;j<row.scratches;j++){
   const i=(start+j)%lines.length;
   const x=Math.min(765,ends[i]+40+rand()*65),y=y0+i*140+jitter(11);
   write(String(10+Math.floor(rand()*89)),x,y,1.05);
   ctx.strokeStyle=ink;ctx.lineWidth=width*.87;
   ctx.beginPath();ctx.moveTo(x-8,y+39);
   for(let k=0;k<10;k++) ctx.quadraticCurveTo(x+38+jitter(28),y+19+jitter(32),x+(k%2?-8:80)+jitter(9),y+20+jitter(25));
   ctx.stroke();
 }
 ctx.resetTransform();
 const src=ctx.getImageData(0,0,W,H),d=src.data;
 const lightX=rand(),lightY=rand(),tint=jitter(.085),strength=.28+rand()*.24;
 for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i+=4){
   const dist=(x/W-lightX)**2+(y/H-lightY)**2;
   const lum=row.exposure*Math.max(.43,1.08-strength*dist);
   const grain=(jitter(1)+jitter(1)+jitter(1))*(4+row.level*3);
   d[i]=d[i]*lum*(1+tint)+grain;d[i+1]=d[i+1]*lum+grain;
   d[i+2]=d[i+2]*lum*(1-tint)+grain+jitter(3);
 }
 ctx.putImageData(src,0,0);
 return canvas.toDataURL("image/jpeg",.88).split(',')[1];
}
(async()=>{
 const browser=await chromium.launch();
 try{
   const page=await browser.newPage();
   for(const row of rows){
     const bytes=await page.evaluate(draw,row);
     fs.writeFileSync('photos/'+row.id+'.jpg',Buffer.from(bytes,'base64'),{flag:'wx'});
   }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
