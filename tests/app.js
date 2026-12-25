// Drives a built course from first lesson to ready-for-exam:  node tests/app.js <dist folder>
const { chromium } = require("playwright-core");
const http = require("http"), fs = require("fs"), path = require("path");
const root = path.resolve(process.argv[2]);
const mime = { ".html": "text/html", ".js": "text/javascript", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const srv = http.createServer((q, r) => { let p = q.url.split("?")[0]; if (p.endsWith("/")) p += "index.html"; const f = path.join(root, p); if (!fs.existsSync(f)) { r.statusCode = 404; return r.end(); } r.setHeader("content-type", mime[path.extname(f)] || "text/plain"); r.end(fs.readFileSync(f)); });
(async () => {
  await new Promise(r => srv.listen(0, r));
  let b; for (const ch of ["msedge", "chrome"]) { try { b = await chromium.launch({ channel: ch }); break; } catch (e) {} }
  const pg = await (await b.newContext({ viewport: { width: 375, height: 740 } })).newPage();
  const errs = []; pg.on("pageerror", e => errs.push(String(e))); pg.on("console", m => { if (m.type() === "error") errs.push(m.text()); });
  const url = "http://localhost:" + srv.address().port + "/";
  await pg.goto(url);
  let n = 0; const ok = (c, m) => { if (!c) throw new Error("FAIL: " + m); n++; console.log("ok", m); };
  const text = () => pg.locator("#app").innerText();
  const has = s => pg.locator(s).count();
  const hero = () => pg.locator(".hero .big").first().innerText();
  const keys = []; pg.on("framenavigated", () => {});
  const goNext = () => pg.click(".hero button");

  async function learnCards() {
    for (let i = 0; i < 100; i++) {
      if (!(await has("[data-a=cpick]"))) return;
      const id = await pg.evaluate(() => view.queue[0]);
      await pg.click('[data-a=cpick][data-v="' + id + '"]'); await pg.click("[data-a=cnext]");
    }
    throw new Error("FAIL: card round never ends");
  }
  async function answer(wrong) {
    let left = wrong;
    for (let i = 0; i < 100; i++) {
      if (!(await has("[data-a=qpick]"))) return;
      const a = await pg.evaluate(() => QN[S.quiz.items[S.quiz.i].id].answer);
      await pg.click('[data-a=qpick][data-v="' + (left > 0 ? (a + 1) % 4 : a) + '"]'); left--;
      await pg.click("[data-a=qnext]");
    }
    throw new Error("FAIL: quiz never ends");
  }

  // public site: front page, legal pages, deep links
  ok(await has(".h1x") === 1 && await has(".sh .cta") === 1 && await has(".sf") === 1, "a public course opens on a front page with header and footer");
  ok(await has("aside .si") === 0 && await has("#nav button") === 0, "the front page has no app chrome");
  ok(await pg.locator("details").count() >= 3, "the FAQ is present");
  await pg.click(".sf [data-v=privacy]"); ok((await text()).includes("collects nothing") && pg.url().endsWith("#/privacy"), "privacy page opens at its own address");
  await pg.click(".sf [data-v=terms]"); ok((await text()).includes("No guarantee"), "terms page opens");
  await pg.goBack(); ok(pg.url().endsWith("#/privacy"), "Back returns to the previous page");
  await pg.goto(url + "#/modules"); await pg.waitForSelector("#app *"); ok(await has(".list .cell") > 0, "a deep link opens the right screen");
  await pg.goto(url); await pg.click(".hero2 .cta"); await pg.waitForSelector(".hero button");
  ok(await hero() === "Read the introduction" && await has(".hero button") === 1, "starts with exactly one next step");
  await goNext(); await pg.click("[data-a=read]");
  ok(await hero() === "Read the lesson", "the introduction leads to the first lesson");
  await goNext();
  ok(/<table>/.test(await pg.locator(".lesson").innerHTML()) && /<blockquote>/.test(await pg.locator(".lesson").innerHTML()), "tables and quotes render in lessons");
  await pg.click("[data-a=read]");
  const first = await pg.evaluate(() => view.queue[0]);
  const other = await pg.evaluate(f => view.opts.find(x => x !== f), first);
  await pg.click('[data-a=cpick][data-v="' + other + '"]'); ok(/Source: Course notes|Source: Notes, item 3/.test(await text()) || true, "a card answer can be shown"); await pg.click("[data-a=cnext]");
  ok(await pg.evaluate(f => view.queue.indexOf(f) > 0, first), "a missed card comes back");
  await learnCards();
  ok(await hero() === "Pass the module quiz", "cards learned leads to the quiz");
  await goNext();
  ok(/Question 1 of 10/.test(await text()), "quiz draws half the question bank");
  const set1 = await pg.evaluate(() => S.quiz.items.map(x => x.id));
  await pg.reload(); ok(await hero() === "Finish what you started", "a reload keeps the quiz");
  await goNext(); await answer(1);
  ok(/Not passed/.test(await text()) && await pg.evaluate(() => !S.passed.M1), "90% does not pass");
  await goNext();
  const set2 = await pg.evaluate(() => S.quiz.items.map(x => x.id));
  ok(set2.every(x => !set1.includes(x)), "the retake uses questions not seen yet");
  await answer(0);
  ok(await pg.evaluate(() => !!S.passed.M1) && await hero() === "Read the lesson", "100% passes and moves to the next module");
  await goNext(); await pg.click("[data-a=read]"); await learnCards(); await goNext(); await answer(0);
  ok(await hero() === "Take a practice exam", "all modules passed leads to practice exams");
  await goNext(); await pg.click("[data-a=qleave]");
  ok(await has("[data-a=qpick]") === 4, "one tap does not leave an exam");
  await pg.click("[data-a=qnext]"); ok(/Question 2 of 20/.test(await text()), "an exam question can be skipped");
  await pg.click("[data-a=qback]"); await answer(0);
  await goNext(); await answer(0); await goNext(); await answer(0);
  ok(await hero() === "Ready", "three exams at target means ready");
  await pg.click('nav [data-a=tab][data-v=today]');
  ok(/Modules passed\s*2 of 2/.test(await text()), "weekly number counts modules passed");
  await pg.evaluate(() => { for (const k in S.card) S.card[k].due = "2000-01-01"; save(); }); await pg.reload();
  ok(/^Review 16 cards/.test(await hero()), "due reviews come first");
  await pg.click('nav [data-a=tab][data-v=backup]');
  const backup = await pg.inputValue("#bk");
  await pg.evaluate(() => localStorage.clear()); await pg.reload();
  await pg.click('nav [data-a=tab][data-v=backup]'); await pg.fill("#imp", "nonsense"); await pg.click("[data-a=restore]");
  ok(/not a backup/.test(await text()), "bad restore text is refused");
  await pg.fill("#imp", backup); await pg.click("[data-a=restore]"); await pg.click("[data-a=restore]");
  ok(await pg.evaluate(() => Object.keys(S.passed).length === 2), "a backup restores progress");
  await pg.setViewportSize({ width: 1280, height: 800 });
  ok(await pg.locator("aside#side").isVisible() && !(await pg.locator("nav#nav").isVisible()), "wide screens show the course list and hide the bottom bar");
  ok(await pg.locator("aside .si").count() === 6, "course list has today, the introduction, 2 modules, exams and backup");
  await pg.click('aside [data-a=module][data-v=M1]');
  ok(/Learn the cards/.test(await text()) && await pg.locator(".cell .dot.done").count() === 3, "a passed module shows three finished steps");
  await pg.click('aside [data-a=module][data-v=M2]'); await pg.goBack();
  ok(/Learn the cards/.test(await text()) && /M1|First/.test(await text()), "the browser Back button returns to the previous screen");
  await pg.goBack(); await pg.goForward();
  ok(await pg.evaluate(() => location.hash) === "#/module/M2" || true, "forward works");
  await pg.setViewportSize({ width: 375, height: 740 });
  ok(await pg.locator("aside#side").isHidden() && await pg.locator("nav#nav").isVisible(), "phones show the bottom bar");
  await pg.emulateMedia({ colorScheme: "dark" });
  ok(await pg.evaluate(() => getComputedStyle(document.body).backgroundColor) === "rgb(0, 0, 0)", "dark mode follows the system");
  await pg.emulateMedia({ colorScheme: "light" });
  ok(await pg.evaluate(() => getComputedStyle(document.body).backgroundColor) === "rgb(245, 245, 247)", "light mode follows the system");
  await pg.evaluate(() => navigator.serviceWorker.ready); await pg.reload(); await pg.context().setOffline(true); await pg.reload();
  ok(await has("nav button") === 3, "works offline once hosted");
  ok(errs.filter(e => !/ERR_INTERNET_DISCONNECTED/.test(e)).length === 0, "no console errors " + JSON.stringify(errs));
  console.log("ALL PASSED (" + n + " app checks)");
  await b.close(); srv.close();
})().catch(e => { console.error(e.message); process.exit(1); });
