const { chromium } = require("playwright-core");
(async()=>{let b;for(const ch of["msedge","chrome"]){try{b=await chromium.launch({channel:ch});break}catch(e){}}
const p=await (await b.newContext({viewport:{width:390,height:800}})).newPage();
await p.goto(process.argv[2]+"#/module/M1");await p.waitForSelector("#app *");
await p.evaluate(()=>{S.read.I0="x";S.read.M1="x";save();act("cards","M1")});
const seen={};let n=0,wrong=0;
for(let i=0;i<300&&await p.locator("[data-a=cpick]").count();i++){const id=await p.evaluate(()=>view.queue[0]);seen[id]=(seen[id]||0)+1;n++;
 const miss=(n%10===0&&seen[id]===1); // deliberately miss every 10th card once
 const pick=await p.evaluate(m=>m?view.opts.find(o=>o!==view.queue[0]):view.queue[0],miss);if(miss)wrong++;
 await p.click(`[data-a=cpick][data-v="${pick}"]`);await p.click("[data-a=cnext]");}
const max=Math.max(...Object.values(seen));
console.log("cards:",Object.keys(seen).length,"presentations:",n,"deliberate misses:",wrong,"max times one card shown:",max,"unmissed repeated:",Object.entries(seen).filter(([k,v])=>v>1).length);
await b.close()})();
