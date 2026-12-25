const { chromium } = require("playwright-core");
(async()=>{let b;for(const ch of["msedge","chrome"]){try{b=await chromium.launch({channel:ch});break}catch(e){}}
const p=await (await b.newContext({viewport:{width:1280,height:800}})).newPage();await p.goto(process.argv[2]);await p.waitForSelector("#app *");
const out={};for(const t of["home","privacy","terms"]){await p.evaluate(x=>act("tab",x),t);out[t]=await p.evaluate(()=>document.body.innerText)}
require("fs").writeFileSync(process.argv[3],JSON.stringify(out));await b.close()})();
