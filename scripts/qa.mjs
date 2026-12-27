import { chromium } from 'playwright-core';
const exe=process.env.CHROME_EXE||`${process.env.HOME}/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell`;
const base=process.env.QA_URL||'http://127.0.0.1:8932/';
const shots=process.env.QA_SHOTS?JSON.parse(process.env.QA_SHOTS):[
 {name:'menu-raptor',query:'jet=5&q=smooth'},
 {name:'chase-sunset',query:'jet=5&auto=1&q=smooth'},
 {name:'cockpit',query:'jet=0&auto=1&cam=cockpit&q=smooth'},
 {name:'menu-warthog',query:'jet=4&q=smooth'},
 {name:'chase-day',query:'jet=3&auto=1&tod=day&q=smooth'},
];
const browser=await chromium.launch({executablePath:exe,args:['--no-sandbox','--use-angle=swiftshader','--disable-gpu-sandbox']});
const page=await browser.newPage({viewport:{width:1280,height:720}});
const errors=[];page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
page.on('pageerror',e=>errors.push(String(e)));
for(const s of shots){
 await page.goto(`${base}?${s.query}`,{waitUntil:'load',timeout:60000});
 await page.waitForFunction(()=>window.__game,{timeout:90000}).catch(()=>{});await page.waitForTimeout(+(process.env.QA_WAIT||8000));
 if(s.keys)for(const k of s.keys){await page.keyboard.down(k);await page.waitForTimeout(1200);await page.keyboard.up(k);}
 await page.screenshot({path:`docs/shot-${s.name}.png`,timeout:120000});
 const info=await page.evaluate(()=>({state:window.__game?.state,score:window.__game?.score,fps:document.getElementById('fps')?.textContent,lock:document.getElementById('lock')?.textContent}));
 console.log(s.name,JSON.stringify(info));
}
console.log(JSON.stringify({errors}));
await browser.close();process.exit(errors.length?1:0);
