const { chromium } = require("playwright-core"); const path=require("path");
(async()=>{let b;for(const ch of["msedge","chrome"]){try{b=await chromium.launch({channel:ch});break}catch(e){}}
const f="file:///"+path.resolve("../courses/itil5-foundation/dist/index.html").replace(/\\/g,"/");
for(const [n,w,h,s,full] of [["home_light",1280,800,"light",true],["home_dark",1280,800,"dark",false],["home_phone",390,844,"light",true]]){const c=await b.newContext({viewport:{width:w,height:h},colorScheme:s});const p=await c.newPage();p.on("pageerror",e=>console.log("ERR",e));await p.goto(f);await p.waitForTimeout(700);await p.screenshot({path:`../courses/itil5-foundation/screenshots/${n}.png`,fullPage:full});await c.close()}
await b.close()})();
