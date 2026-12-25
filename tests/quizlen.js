const { chromium } = require("playwright-core");
(async()=>{let b;for(const ch of["msedge","chrome"]){try{b=await chromium.launch({channel:ch});break}catch(e){}}
const p=await (await b.newContext()).newPage();await p.goto(process.argv[2]+"#/modules");await p.waitForSelector("#app *");
const r=await p.evaluate(()=>MODS.map(m=>{S.quiz=null;startQuiz(pickQuestions(m.questions,quizSize(m)),"module",m.id,"t");const n=S.quiz.items.length;const first=S.quiz.items.map(i=>i.id);S.quiz=null;startQuiz(pickQuestions(m.questions,quizSize(m)),"module",m.id,"t");
 /* mark first set as seen-correct then draw again */ first.forEach(id=>S.seen[id]=true);const second=pickQuestions(m.questions,quizSize(m)).map(q=>q.id);S.quiz=null;return m.id+": bank "+m.questions.length+", quiz "+n+", retake overlap "+second.filter(x=>first.includes(x)).length}));
console.log(r.join("\n"));await b.close()})();
