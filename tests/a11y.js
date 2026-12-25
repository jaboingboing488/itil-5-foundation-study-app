// Accessibility audit with axe-core: node tests/a11y.js <path to dist/index.html or URL>
const { chromium } = require("playwright-core"); const fs = require("fs"), path = require("path");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
(async () => { let b; for (const ch of ["msedge", "chrome"]) { try { b = await chromium.launch({ channel: ch }); break; } catch (e) {} }
 const arg = process.argv[2]; const url = /^https?:/.test(arg) ? arg : "file:///" + path.resolve(arg).replace(/\\/g, "/");
 let total = 0;
 for (const [scheme, w, h] of [["light", 1280, 800], ["dark", 1280, 800], ["light", 390, 800], ["dark", 390, 800]]) {
  const c = await b.newContext({ viewport: { width: w, height: h }, colorScheme: scheme }); const p = await c.newPage();
  await p.goto(url); await p.waitForSelector("#app *");
  const states = {
   home: () => { act("tab", "home") }, privacy: () => act("tab", "privacy"), terms: () => act("tab", "terms"),
   today: () => act("tab", "today"), modules: () => act("tab", "modules"), module: () => act("module", "M1"),
   intro: () => act("lesson", "I0"), lesson: () => act("lesson", "M1"), exams: () => act("exams", ""), backup: () => act("tab", "backup"),
   cards: () => { S.read.M1 = "x"; act("cards", "M1") }, cardPicked: () => { S.read.M1 = "x"; act("cards", "M1"); answerCard(view.queue[0]); render() },
   quiz: () => { act("quiz", "M1") }, quizAnswered: () => { act("quiz", "M1"); const it = S.quiz.items[0]; it.pick = it.order[0]; render() },
  };
  for (const [name, fn] of Object.entries(states)) {
   await p.evaluate(fn); await p.waitForTimeout(250);
   await p.evaluate(axeSrc);
   const r = await p.evaluate(() => axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"] }).then(x => x.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, help: v.help, ex: v.nodes[0].html.slice(0, 110), why: (v.nodes[0].any[0] || v.nodes[0].all[0] || v.nodes[0].none[0] || {}).message }))));
   await p.evaluate(() => { S.quiz = null; save && save(); });
   if (r.length) { total += r.length; console.log(`[${scheme} ${w}] ${name}:`); r.forEach(v => console.log(`   ${v.impact} ${v.id} x${v.n}: ${v.help} | ${v.ex} | ${v.why}`)); }
  }
  await c.close();
 }
 console.log("axe violations:", total); await b.close(); })();
