// Screenshots for the README:  node tests/shots.js <dist folder> <output folder>
const { chromium } = require("playwright-core"); const path = require("path"), fs = require("fs");
const dist = path.resolve(process.argv[2]), out = path.resolve(process.argv[3]); fs.mkdirSync(out, { recursive: true });
(async () => { let b; for (const ch of ["msedge", "chrome"]) { try { b = await chromium.launch({ channel: ch }); break; } catch (e) {} }
  const shot = async (name, w, h, scheme, steps) => { const c = await b.newContext({ viewport: { width: w, height: h }, colorScheme: scheme }); const p = await c.newPage();
    await p.goto("file:///" + dist.replace(/\\/g, "/") + "/index.html"); await p.click(".hero2 .cta"); await p.waitForSelector(".hero button"); await steps(p); await p.waitForTimeout(600); await p.screenshot({ path: path.join(out, name + ".png") }); await c.close(); };
  await shot("desktop_light", 1280, 760, "light", async p => { await p.click(".hero button"); await p.click("[data-a=read]"); });
  await shot("desktop_dark_module", 1280, 760, "dark", async p => { await p.click("aside [data-a=module]"); });
  await shot("phone_quiz", 390, 780, "light", async p => { await p.evaluate(() => { const m = MODS[0]; INTRO.forEach(i => S.read[i.id] = "x"); S.read[m.id] = "x"; m.cards.forEach(c => { S.card[c.id] = { ok: 2, box: 1, due: "2999-01-01" }; }); save(); }); await p.reload(); await p.waitForSelector(".hero button"); await p.click(".hero button"); await p.click("[data-a=qpick]"); });
  await b.close(); })();
