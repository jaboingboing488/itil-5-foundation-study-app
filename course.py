"""Turn source material into a study app.

  python course.py new <name> "Title"   make a course folder
  python course.py extract <name>       sources/ -> text/
  python course.py check <name>         quality gate on the content
  python course.py build <name>         check, then write dist/ and pack/
  python course.py export <name> <dir>  a public-ready repo: app, tests, content, site (no source material)
Add --structure to check or build to skip the source comparison (used where the sources are not present).
"""
import datetime as dt
import html.parser
import json
import math
import pathlib
import re
import shutil
import sys
import unicodedata
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
COURSES = ROOT / "courses"

DEFAULTS = {
    "exam": {"date": "", "questions": 40, "minutes": 60, "pass": 26, "target": 32},
    "study": {"start": "", "spareDays": 4, "practiceDays": 6},
    "rules": {"modulePassPct": 100, "minCards": 8, "minQuestions": 20, "maxIndependentPct": 25, "copyRun": 12},
    "about": {"description": "", "notice": "", "public": False},
}


class Stop(Exception):
    pass


def read_json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Stop(f"missing file: {p}")
    except json.JSONDecodeError as e:
        raise Stop(f"{p.name} is not valid JSON: line {e.lineno}: {e.msg}")


def course_dir(name):
    d = COURSES / name
    if not (d / "course.json").exists():
        raise Stop(f"no course named '{name}'. Start with: python course.py new {name} \"Title\"")
    return d


def load(d):
    c = read_json(d / "course.json")
    for k, v in DEFAULTS.items():
        c[k] = {**v, **c.get(k, {})}
    mods = []
    for m in c.get("modules", []):
        data = read_json(d / "data" / f"{m['id']}.json")
        mods.append({**m, "lesson": data.get("lesson", ""), "cards": data.get("cards", []),
                     "questions": data.get("questions", [])})
    c["modules"] = mods
    return c


# ---------- new / extract ----------
def new(name, title):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise Stop("name must be lowercase letters, numbers and dashes")
    d = COURSES / name
    if d.exists():
        raise Stop(f"{d} already exists")
    for sub in ("sources", "data"):
        (d / sub).mkdir(parents=True)
    cfg = {"id": name, "title": title, **DEFAULTS,
           "study": {**DEFAULTS["study"], "start": dt.date.today().isoformat()}, "modules": []}
    (d / "course.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    print(f"Created {d}\nPut your material in {d / 'sources'}, then open this folder in Claude Code and say:\n"
          f"  build the course {name}")


class _Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def to_text(p):
    ext = p.suffix.lower()
    if ext in (".txt", ".md", ".csv", ".vtt", ".srt"):
        return p.read_text(encoding="utf-8-sig", errors="replace")
    if ext in (".html", ".htm"):
        h = _Text()
        h.feed(p.read_text(encoding="utf-8-sig", errors="replace"))
        return "".join(h.out)
    if ext in (".docx", ".pptx", ".epub"):
        with zipfile.ZipFile(p) as z:
            if ext == ".epub":
                parts = [n for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm"))]
                h = _Text()
                for n in sorted(parts):
                    h.feed(z.read(n).decode("utf-8", "replace"))
                return "".join(h.out)
            want = r"word/document\.xml" if ext == ".docx" else r"ppt/slides/slide(\d+)\.xml"
            parts = sorted((n for n in z.namelist() if re.fullmatch(want, n)),
                           key=lambda n: int(re.sub(r"\D", "", n) or 0))
            out = []
            for n in parts:
                x = z.read(n).decode("utf-8", "replace")
                x = re.sub(r"</(w|a):p>", "\n", x)
                out.append(html.unescape(re.sub(r"<[^>]+>", "", x)))
            return "\n".join(out)
    if ext == ".pdf":
        try:
            import pypdf
        except ImportError:
            raise Stop("PDF support needs pypdf: pip install pypdf")
        return "\n".join((pg.extract_text() or "") for pg in pypdf.PdfReader(str(p)).pages)
    return None


def extract(name):
    d = course_dir(name)
    out = d / "text"
    out.mkdir(exist_ok=True)
    files = sorted(p for p in (d / "sources").rglob("*") if p.is_file())
    if not files:
        raise Stop(f"nothing in {d / 'sources'}")
    bad = []
    for p in files:
        text = to_text(p)
        if text is None:
            bad.append(f"{p.name}: this file type is not read. Save it as PDF, Word or text "
                       "(for audio or video, add a transcript).")
        elif len(text.split()) < 20:
            bad.append(f"{p.name}: almost no text found (a scanned or image-only file needs text recognition first).")
        else:
            (out / (p.name + ".txt")).write_text(text, encoding="utf-8")
            print(f"read {p.name}: {len(text.split())} words")
    if bad:
        raise Stop("could not read:\n  " + "\n  ".join(bad))


# ---------- quality gate ----------
def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)
    return " ".join(re.findall(r"\w+", s.lower()))


def check(name, quiet=False, structure=False):
    d = course_dir(name)
    c = load(d)
    E, W = [], []
    ex, rules = c["exam"], c["rules"]
    if not (0 < ex["pass"] <= ex["target"] <= ex["questions"]) or ex["minutes"] <= 0:
        E.append("exam settings: need 0 < pass <= target <= questions, and minutes > 0")
    if not c["modules"]:
        E.append("course.json has no modules")
    texts = {p.name[:-4]: norm(p.read_text(encoding="utf-8")) for p in (d / "text").glob("*.txt")} \
        if (d / "text").exists() else {}
    if structure:
        texts = {}
    elif not texts:
        E.append("no source text. Run: python course.py extract " + name)
    seen_id, seen_q, seen_term, cited = {}, {}, {}, {k: [] for k in texts}
    items = independent = longest = nq = 0

    def source_ok(item, where):
        nonlocal items, independent
        items += 1
        if item.get("independent"):
            independent += 1
            return
        s = item.get("source") or {}
        f, quote = s.get("file", ""), norm(s.get("quote") or s.get("ref") or "")
        if structure:
            if not (s.get("label") and (s.get("quote") or s.get("ref") or s.get("traced"))):
                E.append(f"{where}: source needs a file, a quote or ref, and a label")
            return
        if not s.get("label"):
            E.append(f"{where}: source needs a label that readers will see")
        if f not in texts:
            E.append(f"{where}: source file '{f}' not found (mark it independent if it is not from your material)")
        elif not s.get("ref") and len(quote.split()) < 5:
            E.append(f"{where}: source quote needs at least 5 words")
        elif s.get("ref") and not quote:
            E.append(f"{where}: empty ref")
        elif f" {quote} " not in f" {texts[f]} ":
            E.append(f"{where}: quote is not in {f}")
        else:
            cited[f].append(quote)

    def unique(table, key, where, what):
        if key in table:
            E.append(f"{where}: {what} already used by {table[key]}")
        table[key] = where

    mids = [m["id"] for m in c["modules"]]
    if len(mids) != len(set(mids)):
        E.append("two modules share an id")
    for m in c["modules"]:
        mid = m["id"]
        if len(m["lesson"].split()) < 80:
            E.append(f"{mid}: lesson is missing or under 80 words")
        if m.get("intro"):
            if m["cards"] or m["questions"]:
                E.append(f"{mid}: an introduction has a lesson only")
            continue
        if len(m["cards"]) < rules["minCards"]:
            E.append(f"{mid}: {len(m['cards'])} cards, needs {rules['minCards']}")
        if len(m["questions"]) < rules["minQuestions"]:
            E.append(f"{mid}: {len(m['questions'])} questions, needs {rules['minQuestions']} "
                     "so a pass cannot come from memorising one set")
        for k in m["cards"]:
            w = f"card {k.get('id', '?')}"
            term, meaning = k.get("term", "").strip(), k.get("meaning", "").strip()
            if not (k.get("id") and term and meaning):
                E.append(f"{w}: needs id, term and meaning")
                continue
            unique(seen_id, k["id"], w, "id")
            unique(seen_term, norm(term), w, "term")
            if f" {norm(term)} " in f" {norm(meaning)} ":
                E.append(f"{w}: the meaning contains the term, which gives the answer away")
            source_ok(k, w)
        for q in m["questions"]:
            w = f"question {q.get('id', '?')}"
            opts, a = q.get("options", []), q.get("answer")
            if not (q.get("id") and q.get("q") and q.get("why")):
                E.append(f"{w}: needs id, q and why")
                continue
            unique(seen_id, q["id"], w, "id")
            unique(seen_q, norm(q["q"]), w, "wording")
            if len(opts) != 4 or len({norm(o) for o in opts}) != 4:
                E.append(f"{w}: needs 4 different options")
            elif not isinstance(a, int) or not 0 <= a < 4:
                E.append(f"{w}: answer must be 0 to 3")
            else:
                nq += 1
                longest += all(len(opts[a]) > len(o) for i, o in enumerate(opts) if i != a)
                if any(re.search(r"\b(all|none|both) of (the )?(above|these)\b", o, re.I) for o in opts):
                    E.append(f"{w}: no 'all/none of the above' options")
            source_ok(q, w)
    if not structure and rules["copyRun"]:
        grams = set()
        n = rules["copyRun"]
        for t in texts.values():
            w = t.split()
            grams.update(" ".join(w[i:i + n]) for i in range(len(w) - n + 1))
        allow = [norm(a) for a in c.get("allowCopy", [])]
        names = sorted({norm(re.sub(r"\s*\(.*?\)", "", k["term"])) for m in c["modules"] for k in m["cards"]}
                       | {norm(a) for a in c.get("allowTerms", [])}, key=len, reverse=True)
        names = [x for x in names if x]

        def copied(label, text):
            t = f" {norm(text)} "
            for x in names:  # names of defined terms are facts, not wording
                t = t.replace(f" {x} ", " zzname ")
            w = t.split()
            for i in range(len(w) - n + 1):
                g = " ".join(w[i:i + n])
                if g in grams and not any(g in a for a in allow):
                    E.append(f"{label}: {n} words in a row are copied from a source: \"{g}\"")
                    return
        for m in c["modules"]:
            copied(f"{m['id']} lesson", m["lesson"])
            for k in m["cards"]:
                copied(f"card {k['id']}", k["meaning"])
            for q in m["questions"]:
                copied(f"question {q['id']}", " ".join([q["q"], q["why"]] + q["options"]))
    if nq and longest / nq > 0.45:
        E.append(f"the right answer is the longest option in {longest} of {nq} questions; "
                 "it can be guessed by length. Even out the options.")
    if nq and nq < ex["questions"]:
        E.append(f"{nq} questions in total; a practice exam needs {ex['questions']}")
    if items and 100 * independent / items > rules["maxIndependentPct"]:
        E.append(f"{independent} of {items} items are not from your material "
                 f"(limit {rules['maxIndependentPct']}%)")
    # coverage: which stretches of the material nothing was built from
    for f, t in texts.items():
        words = t.split()
        blocks = [" ".join(words[i:i + 400]) for i in range(0, len(words), 400)]
        if not cited[f]:
            continue  # background reading that nothing cites: only cited files are held to coverage
        empty = [i for i, b in enumerate(blocks) if not any(q in b for q in cited[f])]
        if empty:
            W.append(f"{f}: nothing cites {len(empty)} of {len(blocks)} sections "
                     f"(first one starts: \"{blocks[empty[0]][:60]}...\")")
    if not quiet:
        for x in W:
            print("note:", x)
    if E:
        raise Stop(f"{len(E)} problem(s):\n  " + "\n  ".join(E[:60]))
    cards = sum(len(m["cards"]) for m in c["modules"])
    print(f"check passed: {len([m for m in c['modules'] if not m.get('intro')])} modules, {cards} cards, {nq} questions, "
          f"{independent} of {items} marked independent")
    return c


# ---------- build ----------
def schedule(c):
    """Days per module between the start date and the exam, with spare and practice days held back."""
    ex, st = c["exam"], c["study"]
    if not ex["date"]:
        return []
    start = dt.date.fromisoformat(st["start"]) if st["start"] else dt.date.today()
    exam = dt.date.fromisoformat(ex["date"])
    days = (exam - start).days - st["spareDays"] - st["practiceDays"]
    mods = [m for m in c["modules"] if not m.get("intro")]
    if days < len(mods):
        raise Stop(f"not enough days before {exam}: {max(days, 0)} study days for {len(mods)} modules. "
                   "Move the exam date or reduce spare and practice days.")
    weight = [len(m["cards"]) + len(m["questions"]) for m in mods]
    share = [1 + math.floor((days - len(mods)) * w / sum(weight)) for w in weight]
    order = sorted(range(len(mods)), key=lambda i: -weight[i])
    for i in range(days - sum(share)):
        share[order[i % len(order)]] += 1
    plan, day = [], start
    for m, n in zip(mods, share):
        end = day + dt.timedelta(days=n - 1)
        plan.append({"id": m["id"], "start": day.isoformat(), "end": end.isoformat()})
        day = end + dt.timedelta(days=1)
    return plan


AI_BOTS = "".join(f"User-agent: {b}\nDisallow: /\n\n" for b in (
    "GPTBot", "ChatGPT-User", "OAI-SearchBot", "ClaudeBot", "Claude-Web", "anthropic-ai", "CCBot", "Google-Extended",
    "Applebot-Extended", "PerplexityBot", "Perplexity-User", "Bytespider", "Amazonbot", "cohere-ai", "Meta-ExternalAgent",
    "FacebookBot", "Diffbot", "ImagesiftBot", "omgili", "Timpibot", "YouBot", "DuckAssistBot", "MistralAI-User"))
AI_TXT = ("# Content use policy\nUser-Agent: *\nDisallow: /\n# This site may be read by people who are studying. Automated collection, "
          "copying and use for AI training are not permitted without written permission.\n")


def extra_meta(c):
    """Canonical address, social preview image and site name, when the course has a public address."""
    ab = c["about"]; url = (ab.get("url") or "").strip()
    brand = html.escape(ab.get("brand") or c["title"], quote=True)
    out = f'<meta property="og:site_name" content="{brand}"><meta name="application-name" content="{brand}">'
    if url and ab.get("public"):
        u = html.escape(url if url.endswith("/") else url + "/", quote=True)
        out += (f'<link rel="canonical" href="{u}"><meta property="og:url" content="{u}">'
                f'<meta property="og:image" content="{u}icon-512.png"><meta property="og:image:alt" content="{brand} logo">'
                '<meta name="twitter:card" content="summary">')
    return out


def render(c):
    seed = {k: c[k] for k in ("id", "title", "exam", "study", "rules")}
    seed["plan"] = schedule(c)
    seed["about"] = c["about"]

    def public(i):  # quotes and refs never ship; the reader sees the label
        o = {k: v for k, v in i.items() if k != "source"}
        o["label"] = "Independent wording" if i.get("independent") else (i.get("source") or {}).get("label", "")
        return o
    seed["modules"] = [{"id": m["id"], "title": m["title"], "intro": bool(m.get("intro")), "lesson": m["lesson"],
                        "cards": [public(k) for k in m["cards"]],
                        "questions": [public(q) for q in m["questions"]]} for m in c["modules"]]
    eng = ROOT / "engine"
    blob = json.dumps(seed, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (eng / "app.html").read_text(encoding="utf-8")
    page = page.replace("__STYLE__", (eng / "style.css.html").read_text(encoding="utf-8-sig"))
    ab = c["about"]
    desc = html.escape(ab.get("description") or c["title"], quote=True)
    page = page.replace("__ROBOTS__", ('<meta name="robots" content="index,follow,noai,noimageai"><meta name="copyright" content="All rights reserved. No scraping, republishing or AI training without written permission.">' if ab.get("public") else '<meta name="robots" content="noindex">'))
    page = page.replace("__DESC__", f'<meta name="description" content="{desc}"><meta property="og:title" content="{html.escape(c["title"], quote=True)}"><meta property="og:description" content="{desc}"><meta property="og:type" content="website">' + extra_meta(c))
    page = page.replace("__TITLE__", html.escape(c["title"])).replace("__SEED__", blob)
    return page, seed


def pack(c, plan, out):
    nb = out / "notebooklm"
    nb.mkdir(parents=True, exist_ok=True)
    mapping = [f"# Module map: {c['title']}", ""]
    real = [m for m in c["modules"] if not m.get("intro")]
    for i, m in enumerate(real, 1):
        head = f"Module {i}: {m['title']}"
        lines = [f"# {head}", "", m["lesson"].strip(), "", "## Terms"]
        lines += [f"- **{k['term']}**: {k['meaning']}" for k in m["cards"]]
        lines += ["", "## Questions and answers"]
        for q in m["questions"]:
            lines.append(f"- {q['q']} Answer: {q['options'][q['answer']]}. {q['why']}")
        (nb / f"{i:02d} Module {i}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        mapping.append(f"## {head}")
        groups = {}
        for k in m["cards"]:
            groups.setdefault(k.get("group", ""), []).append(k["term"])
        for g, terms in groups.items():
            mapping += ([f"### {g}"] if g else []) + [f"- {t}" for t in terms]
        mapping.append("")
    (nb / "00 Module map.md").write_text("\n".join(mapping), encoding="utf-8")
    (out / "notebooklm-steps.md").write_text(
        "# NotebookLM\n"
        "1. New notebook. Add every file in the notebooklm folder as a source. Add nothing else, "
        "so it matches the app.\n"
        "2. For each module: select only that module's file, make an Audio Overview, and name it after "
        "the module. Instruction: \"Cover only this module, in order. Say each term and its meaning. "
        "No small talk.\"\n"
        "3. Select only '00 Module map', make a Mind Map. Instruction: \"Follow the outline exactly. "
        "Do not add, merge, rename or drop anything.\" Expand it and check it against the outline.\n",
        encoding="utf-8")
    if plan:
        titles = {m["id"]: f"Module {i}: {m['title']}" for i, m in enumerate([m for m in c["modules"] if not m.get("intro")], 1)}
        rows = [f"| {p['start']} to {p['end']} | {titles[p['id']]} |" for p in plan]
        st = c["study"]
        (out / "study-plan.md").write_text(
            f"# Study plan: {c['title']}\n\nExam: {c['exam']['date']}\n\n| Days | Work on |\n|---|---|\n"
            + "\n".join(rows)
            + f"\n| then {st['spareDays']} days | Spare, for catching up |\n"
              f"| last {st['practiceDays']} days | Practice exams |\n\n"
              f"- Move on only at {c['rules']['modulePassPct']}% on the module quiz.\n"
              "- Weekly check: modules passed.\n"
              f"- A missed day shifts everything. More than {st['spareDays']} days behind: move the exam date.\n",
            encoding="utf-8")


def build(name, structure=False):
    d = course_dir(name)
    c = check(name, structure=structure)
    page, seed = render(c)
    dist = d / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "index.html").write_text(page, encoding="utf-8")
    for icon in ("icon-192.png", "icon-512.png", "apple-touch-icon.png"):
        shutil.copy(ROOT / "engine" / icon, dist / icon)
    ab = c["about"]
    short = ab.get("shortName") or ""
    if not short:  # longest run of whole words that fits the 12 characters phones show
        for w in (ab.get("brand") or c["title"]).split():
            if len((short + " " + w).strip()) > 12: break
            short = (short + " " + w).strip()
        short = short or c["title"][:12]
    (dist / "manifest.webmanifest").write_text(json.dumps({
        "name": c["title"], "short_name": short, "display": "standalone", "start_url": "./", "scope": "./",
        "theme_color": "#f5f5f7", "background_color": "#f5f5f7",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]}), encoding="utf-8")
    stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S")
    (dist / "sw.js").write_text(
        (ROOT / "engine" / "sw.js").read_text(encoding="utf-8").replace("__CACHE__", f"{name}-{stamp}")
        .replace("__PREFIX__", name + "-"), encoding="utf-8")
    url = (ab.get("url") or "").strip()
    if ab.get("public") and url:
        base = url if url.endswith("/") else url + "/"
        (dist / "robots.txt").write_text(AI_BOTS + f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8")
        (dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
                                          + html.escape(base) + "</loc></url></urlset>\n", encoding="utf-8")
    if ab.get("public"):
        (dist / "ai.txt").write_text(AI_TXT, encoding="utf-8")
    pack(c, seed["plan"], d / "pack")
    print(f"built {dist / 'index.html'}")


# ---------- export ----------
README = """# {title}

{description}

{live}{shots}
## How it works
- **One next step.** The Today screen always shows the single thing to do: due reviews, then the lesson, the cards, the module quiz, and finally practice exams.
- **Graded by the app.** Cards ask you to pick the term for a meaning; quizzes are scored for you. Nothing relies on self-assessment.
- **A pass means {pct}%.** A module counts as passed only at {pct}% on its quiz. Each retake draws questions you have not seen yet.
- **Ready means three in a row.** Practice exams follow the real format ({eq} questions, {em} minutes) and unlock readiness after three results at the target score in a row.
- **Light and dark, phone and desktop,** keyboard and screen reader friendly, and it works offline once opened.

## What is in it
{modules} modules, {cards} cards and {questions} questions. Every card shows where it comes from: a syllabus criterion, a glossary entry, or "Independent wording" ({indep} of {items} items).

## How the content is checked
`python course.py check {name}` runs these gates; the build stops if any fails:
- every source reference exists in the source text (the source files are not published);
- no run of {copy} or more words is copied from a source;
- no repeated question wording, four distinct options, no "all of the above", no answers that give themselves away by length;
- every module has enough questions that a pass cannot come from remembering one set.

## Use and copyright
All rights reserved. You may use the hosted app to study and share its link. Copying, scraping or republishing the content, or using it to train or evaluate AI models, is not permitted without written permission. Automated crawlers are asked to stay out in `robots.txt` and `ai.txt`. See `LICENSE`.

## Build and test
```
pip install -r requirements.txt
python course.py build {name}
cd tests && npm install && npm test
```
The repository runs the tests on every push. The app is a single HTML file with no dependencies and no tracking; progress is stored in your own browser.

{notice}
"""


def export(name, dest):
    d = course_dir(name)
    c = check(name)
    build(name)
    out = pathlib.Path(dest).resolve()
    if out.exists() and any(out.iterdir()):
        raise Stop(f"{out} is not empty")
    ignore = shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "engine", out / "engine", ignore=ignore)
    shutil.copytree(ROOT / "tests", out / "tests", ignore=ignore)
    shutil.copy(ROOT / "course.py", out / "course.py")
    shutil.copy(ROOT / "requirements.txt", out / "requirements.txt")
    (out / "courses" / name).mkdir(parents=True)
    shutil.copy(d / "course.json", out / "courses" / name / "course.json")
    (out / "courses" / name / "data").mkdir()
    for f in (d / "data").glob("*.json"):  # quotes stay private: keep the file name, label and a traced mark
        data = json.loads(f.read_text(encoding="utf-8-sig"))
        for it in data.get("cards", []) + data.get("questions", []):
            sc = it.get("source")
            if sc:
                sc.pop("quote", None)
                sc["traced"] = True
        (out / "courses" / name / "data" / f.name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copytree(d / "dist", out / "docs", ignore=shutil.ignore_patterns("sw.js"))
    (out / "docs" / "sw.js").write_text((d / "dist" / "sw.js").read_text(encoding="utf-8"), encoding="utf-8")
    (out / "docs" / ".nojekyll").write_text("", encoding="utf-8")
    if c["about"].get("public"):
        owner = c["about"].get("owner") or "The owner"
        (out / "LICENSE").write_text(
            f"Copyright (c) {dt.date.today().year} {owner}. All rights reserved.\n\n"
            "This work is published so that people can read it and use the hosted app to study. No license is granted to copy, "
            "scrape, redistribute, republish or adapt the code, lessons, flashcards or questions, or to use any of it to train, "
            "tune or evaluate machine-learning or AI models, without written permission from the owner.\n\n"
            "Viewing the repository and using the hosted app for personal study is permitted. Forking on GitHub is permitted only "
            "as GitHub's terms of service require.\n", encoding="utf-8")
        (out / "SECURITY.md").write_text(
            "# Reporting a problem\n\nTo report a security problem, open a private security advisory on this repository "
            "(Security tab, Report a vulnerability). Please do not post details publicly.\n", encoding="utf-8")
    shots = d / "screenshots"
    if shots.exists():
        shutil.copytree(shots, out / "docs" / "img")
    mods = [m for m in c["modules"] if not m.get("intro")]
    items = sum(len(m["cards"]) + len(m["questions"]) for m in mods)
    indep = sum(bool(i.get("independent")) for m in mods for i in m["cards"] + m["questions"])
    ab = c["about"]
    live = f"**Live:** {ab['url']}\n\n" if ab.get("url") else ""
    CAP = {"home_light": "Front page", "home_dark": "Front page, dark theme", "home_phone": "Front page on a phone",
           "desktop_light": "Study screen", "desktop_dark_module": "Module screen, dark theme", "phone_quiz": "Quiz on a phone"}
    order = [k for k in CAP if (shots / f"{k}.png").exists()] if shots.exists() else []
    cells = "".join(f'<td align="center" valign="top"><img src="docs/img/{k}.png" width="300" alt="{CAP[k]}"><br><sub>{CAP[k]}</sub></td>' for k in order)
    shot_md = "<table><tr>" + cells[: cells.index("</td>", cells.index("</td>", cells.index("</td>") + 1) + 1) + 5] + "</tr><tr>" + cells[cells.index("</td>", cells.index("</td>", cells.index("</td>") + 1) + 1) + 5:] + "</tr></table>\n" if len(order) >= 4 else "".join(f'![{CAP[k]}](docs/img/{k}.png)\n' for k in order)
    (out / "README.md").write_text(README.format(
        title=c["title"], description=ab.get("description", ""), live=live, shots=(shot_md + "\n") if shot_md else "",
        pct=c["rules"]["modulePassPct"], eq=c["exam"]["questions"], em=c["exam"]["minutes"], modules=len(mods),
        cards=sum(len(m["cards"]) for m in mods), questions=sum(len(m["questions"]) for m in mods),
        indep=indep, items=items, copy=c["rules"]["copyRun"], name=name, notice=ab.get("notice", "")), encoding="utf-8")
    wf = out / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "test.yml").write_text(f"""name: test
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {{python-version: "3.12"}}
      - uses: actions/setup-node@v4
        with: {{node-version: 22}}
      - run: pip install -r requirements.txt
      - run: cd tests && npm install --no-audit --no-fund
      - run: python tests/test.py
      - run: python course.py build {name} --structure
      - run: diff courses/{name}/dist/index.html docs/index.html
      - run: node tests/a11y.js docs/index.html
""", encoding="utf-8")
    (out / ".gitignore").write_text("tests/node_modules/\n__pycache__/\ncourses/*/dist/\ncourses/*/pack/\ncourses/*/sources/\ncourses/*/text/\n", encoding="utf-8")
    print(f"exported to {out}")



def main(argv):
    cmds = {"new": (new, 2), "extract": (extract, 1), "check": (check, 1), "build": (build, 1), "export": (export, 2)}
    flag = [a for a in argv if a == "--structure"]
    argv = [a for a in argv if a != "--structure"]
    if not argv or argv[0] not in cmds or len(argv) - 1 != cmds[argv[0]][1]:
        print(__doc__)
        return 2
    try:
        if argv[0] == "check":
            check(argv[1], structure=bool(flag))
        elif argv[0] == "build":
            build(argv[1], structure=bool(flag))
        else:
            cmds[argv[0]][0](*argv[1:])
    except Stop as e:
        print("STOPPED:", e)
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
