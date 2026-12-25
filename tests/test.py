"""Everything the template promises, checked:  python tests/test.py"""
import contextlib, io, json, pathlib, subprocess, sys, tempfile, zipfile, datetime as dt

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import course  # noqa: E402

N = 0


def ok(cond, what):
    global N
    if not cond:
        raise SystemExit("FAIL: " + what)
    N += 1
    print("ok", what)


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = course.main(list(argv))
    return code, buf.getvalue()


def sentence(m, i):
    return f"In area {m} the widget numbered {i} is used to handle task {i} safely."


def pdf(path, text):
    stream = f"BT /F1 10 Tf 20 700 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n" % len(stream) + stream + b"\nendstream",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj" % i + o + b"endobj\n"
    x = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x
    path.write_bytes(bytes(out))


def content(mid):
    cards = [{"id": f"{mid}-c{i}", "term": f"Term {mid} {i}", "meaning": f"The idea that handles job number {i} here",
              "group": "First group" if i < 4 else "Second group",
              "source": {"file": "notes.txt", "quote": sentence(mid, i), "label": "Course notes"}} for i in range(8)]
    qs = [{"id": f"{mid}-q{i}", "q": f"What handles task {i} in area {mid}?",
           "options": [f"widget {i} A", f"widget {i} B", f"widget {i} C", f"widget {i} D"], "answer": i % 4,
           "why": "The notes say so.", "source": {"file": "notes.txt", "quote": sentence(mid, i), "label": "Course notes"}} for i in range(20)]
    return {"lesson": "## What this covers\n\n" + " ".join(f"Point {i} explains, using different words, how one small part of this area fits with the rest of it." for i in range(8)) + "\n\n| Name | Use |\n|---|---|\n| a | b |\n\n> A short note.", "cards": cards,
            "questions": qs}


with tempfile.TemporaryDirectory() as tmp:
    course.COURSES = pathlib.Path(tmp)
    ok(run("new", "demo", "Demo <Course>")[0] == 0, "a new course folder is created")
    d = course.COURSES / "demo"

    # reading source files
    src = d / "sources"
    (src / "notes.txt").write_text("\n".join(sentence(m, i) for m in ("M1", "M2") for i in range(20)), "utf-8")
    words = " ".join(f"word{i}" for i in range(30))
    (src / "page.html").write_text(f"<html><style>x</style><body><p>{words} &amp; done</p></body></html>", "utf-8")
    with zipfile.ZipFile(src / "doc.docx", "w") as z:
        z.writestr("word/document.xml", f"<w:document><w:p><w:t>{words}</w:t></w:p></w:document>")
    with zipfile.ZipFile(src / "deck.pptx", "w") as z:
        z.writestr("ppt/slides/slide1.xml", f"<p><a:p><a:t>{words}</a:t></a:p></p>")
    pdf(src / "paper.pdf", words)
    code, out = run("extract", "demo")
    ok(code == 0 and all("word29" in (d / "text" / f"{n}.txt").read_text("utf-8")
                         for n in ("page.html", "doc.docx", "deck.pptx", "paper.pdf")),
       "text, web page, Word, slides and PDF are read " + ("" if code == 0 else out))
    (src / "clip.mp3").write_bytes(b"x")
    ok(run("extract", "demo")[0] == 1, "an unreadable file stops the run instead of being skipped")
    (src / "clip.mp3").unlink()

    # the quality gate
    cfg = json.loads((d / "course.json").read_text("utf-8"))
    cfg["modules"] = [{"id": "I0", "title": "Start here", "intro": True}, {"id": "M1", "title": "First"}, {"id": "M2", "title": "Second"}]
    cfg["about"] = {"description": "A demo course", "notice": "Not affiliated with anyone.", "public": True}
    cfg["exam"] = {"date": (dt.date.today() + dt.timedelta(days=40)).isoformat(), "questions": 20, "minutes": 30,
                   "pass": 13, "target": 16}
    (d / "course.json").write_text(json.dumps(cfg), "utf-8")
    good = {m: content(m) for m in ("M1", "M2")}
    good["I0"] = {"lesson": "## Welcome\n\n" + " ".join(f"This introduction sentence number {i} is written fresh so it shares no long run of words with the notes." for i in range(8))}

    def write(data):
        for m, v in data.items():
            (d / "data" / f"{m}.json").write_text(json.dumps(v), "utf-8")

    def rejects(change, expect, what):
        bad = json.loads(json.dumps(good))
        change(bad["M1"])
        write(bad)
        code, out = run("check", "demo")
        ok(code == 1 and expect in out, "rejects " + what)

    write(good)
    code, out = run("check", "demo")
    ok(code == 0, "good content passes " + ("" if code == 0 else out))
    rejects(lambda m: m["questions"][0]["source"].update(quote="this sentence was made up by someone"), "quote is not in", "an invented quote")
    rejects(lambda m: m["cards"][0].pop("source"), "not found", "an item with no source")
    rejects(lambda m: m["questions"][1].update(q=m["questions"][0]["q"]), "wording already used", "repeated question wording")
    rejects(lambda m: m["questions"][0].update(options=["a", "a", "b", "c"]), "4 different options", "duplicate options")
    rejects(lambda m: m["questions"][0]["options"].__setitem__(3, "All of the above"), "above", "'all of the above'")
    bad = json.loads(json.dumps(good))
    for m in bad.values():
        for q in m.get("questions", []):
            q["options"][q["answer"]] = "a much longer and more detailed right answer"
    write(bad)
    ok("longest option" in run("check", "demo")[1], "rejects answers guessable by length")
    rejects(lambda m: m["cards"][0].update(meaning="Term M1 0 is this"), "gives the answer away", "a card that gives itself away")
    rejects(lambda m: m.update(questions=m["questions"][:8]), "needs 20", "too few questions to prevent memorising")
    rejects(lambda m: [i.update(independent=True) for i in m["questions"]] and None, "not from your material", "mostly invented content")

    rejects(lambda m: m["cards"][0]["source"].pop("label"), "label", "a source with no label")
    rejects(lambda m: m.update(lesson=m["lesson"] + " " + sentence("M1", 3)), "copied from a source", "text copied from the source")
    rejects(lambda m: m["cards"][0].update(source={"file": "notes.txt", "ref": "no such thing anywhere", "label": "x"}), "not in notes.txt", "a reference that is not in the source")
    ref = json.loads(json.dumps(good))
    ref["M1"]["cards"][0]["source"] = {"file": "notes.txt", "ref": "widget numbered 3", "label": "Notes, item 3"}
    write(ref)
    ok(run("check", "demo")[0] == 0, "a reference to a named item is accepted")
    intro_bad = json.loads(json.dumps(good)); intro_bad["I0"]["cards"] = content("M1")["cards"]
    write(intro_bad)
    ok("lesson only" in run("check", "demo")[1], "an introduction cannot carry cards")
    write(good)
    code, out = run("check", "demo", "--structure")
    ok(code == 0, "structure-only check works without source text")

    write(good)
    code, out = run("build", "demo")
    ok(code == 0, "builds " + ("" if code == 0 else out))
    page = (d / "dist" / "index.html").read_text("utf-8")
    ok('"quote"' not in page and "widget numbered 19 is used" not in page and '"ref"' not in page, "source quotes and references are not shipped in the app")
    ok("Course notes" in page and 'name="description"' in page and "noindex" not in page and "noai" in page, "labels ship, and a public course is indexable")
    ok("<title>Demo &lt;Course&gt;</title>" in page, "the title is escaped")
    plan = course.schedule(course.load(d))
    last = dt.date.fromisoformat(plan[-1]["end"])
    ok((dt.date.fromisoformat(cfg["exam"]["date"]) - last).days == 4 + 6 + 1, "the plan keeps spare and practice days before the exam")
    ok((d / "pack" / "study-plan.md").exists() and "### Second group" in (d / "pack" / "notebooklm" / "00 Module map.md").read_text("utf-8"),
       "study plan and NotebookLM files are written")
    cfg["exam"]["date"] = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    (d / "course.json").write_text(json.dumps(cfg), "utf-8")
    ok("not enough days" in run("build", "demo")[1], "an impossible exam date is refused")

    cfg["exam"]["date"] = (dt.date.today() + dt.timedelta(days=40)).isoformat()
    (d / "course.json").write_text(json.dumps(cfg), "utf-8")
    code, out = run("export", "demo", str(pathlib.Path(tmp) / "out"))
    o = pathlib.Path(tmp) / "out"
    exported_wf = (o / ".github" / "workflows" / "test.yml").read_text("utf-8") if (o / ".github" / "workflows" / "test.yml").exists() else ""
    ok(code == 0 and (o / "docs" / "index.html").exists() and (o / "README.md").exists() and (o / ".github" / "workflows" / "test.yml").exists(), "a public repo is exported " + ("" if code == 0 else out))
    ok((o / "requirements.txt").exists() and "pypdf" in (o / "requirements.txt").read_text("utf-8")
       and "requirements.txt" in exported_wf, "the export installs PDF support in CI")
    ok(not (o / "courses" / "demo" / "sources").exists() and not (o / "courses" / "demo" / "text").exists()
       and "widget numbered" not in "".join(p.read_text("utf-8", errors="ignore") for p in o.rglob("*") if p.is_file() and p.suffix in (".json", ".html", ".md")),
       "the export carries no source material")
    r = subprocess.run(["node", str(HERE / "app.js"), str(d / "dist")])
    ok(r.returncode == 0, "the built app works end to end")

root = HERE.parent
ok("pypdf" in (root / "requirements.txt").read_text("utf-8"), "PDF support is declared in requirements.txt")
ok("requirements.txt" in (root / ".github" / "workflows" / "test.yml").read_text("utf-8"), "CI installs PDF support from requirements.txt")

print(f"ALL PASSED ({N} template checks)")
