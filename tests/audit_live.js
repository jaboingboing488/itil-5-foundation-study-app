const { chromium } = require("playwright-core");
(async () => { let b; for (const ch of ["msedge","chrome"]) { try { b = await chromium.launch({channel: ch}); break; } catch(e){} }
 const url = process.argv[2], bad = [], errs = [];
 const c = await b.newContext({ viewport:{width:1280,height:800}}); const p = await c.newPage();
 p.on("console", m => { if (m.type()==="error") errs.push(m.text()); }); p.on("pageerror", e => errs.push(String(e)));
 await p.goto(url); await p.waitForSelector("#app *");
 const meta = await p.evaluate(() => ({title: document.title, robots: (document.querySelector('meta[name=robots]')||{}).content||null, desc: (document.querySelector('meta[name=description]')||{}).content, mods: MODS.length, intro: INTRO.length, cards: MODS.reduce((a,m)=>a+m.cards.length,0), qs: MODS.reduce((a,m)=>a+m.questions.length,0)}));
 console.log(JSON.stringify(meta));
 // every text field scan
 const txt = await p.evaluate(() => JSON.stringify([MODS, INTRO]));
 for (const re of [/\bbook\b/i,/homeward/i,/gmail/i,/focus\.v2/i,/TODO|FIXME|lorem/i,/\bquote\b/,/undefined|NaN/,/\[\[|\]\]/,/Lesson [AB]\b/,/open-exam/i]) { const m = txt.match(re); if (m) bad.push(String(re)+" -> "+txt.slice(Math.max(0,m.index-50),m.index+60)); }
 // click every route and quiz every module
 for (const r of ["today","modules","play","backup"]) { await p.evaluate(h => location.hash = "#/"+h, r).catch(()=>{}); await p.waitForTimeout(150); }
 const ids = await p.evaluate(() => [...INTRO, ...MODS].map(m => m.id));
 for (const id of ids) { await p.evaluate(i => { location.hash = "#/lesson/"+i; }, id); await p.waitForTimeout(150);
   const t = await p.innerText("#app"); if (t.length < 300) bad.push("short lesson "+id+" "+t.length);
   if (/undefined|NaN|\*\*|\n\|/.test(t)) bad.push("render artefact in lesson "+id+": "+(t.match(/undefined|NaN|\*\*|\|/)||[""])[0]); }
 // horizontal overflow at phone width
 const mp = await b.newPage({viewport:{width:360,height:740}}); await mp.goto(url); await mp.waitForSelector("#app *");
 for (const id of ids) { await mp.evaluate(i => location.hash="#/lesson/"+i, id); await mp.waitForTimeout(100); if (await mp.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)) bad.push("overflow at 360px in "+id); }
 // offline
 await p.waitForTimeout(1500); await c.setOffline(true); await p.reload().catch(()=>{}); await p.waitForTimeout(800);
 const off = await p.evaluate(()=>typeof MODS!=="undefined"&&MODS.length).catch(()=>false); if (off!==6) bad.push("offline reload failed");
 console.log("console errors:", errs.length, errs.slice(0,3)); console.log("problems:", bad.length); bad.forEach(x=>console.log(" -",x));
 await b.close(); })();
