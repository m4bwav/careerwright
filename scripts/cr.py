#!/usr/bin/env python3
# Practice log (score --log, weak, --focus-weak): written fresh from harvest notes alla-career-memory, idea from https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_apps_with_memory_tutorials/adk_career_coach_agent_memory (Apache-2.0).
"""careerwright CLI: job-hunt checks and records, standard library only.

Commands:
  keywords POSTING RESUME     posting terms present in or missing from a resume
  lint RESUME                 ATS-safety checks (columns, tables, sections, contact)
  render RESUME.json          JSON Resume to single-column markdown
  track add|move|list|due     application tracker (JSON file)
  track import-leads LEADS.md add leads from a markdown list to the tracker
  interview                   STAR mock-interview questions as an askwright file
  score ANSWER [--log]        STAR rubric for an answer; --log keeps it in practice.jsonl
  weak [--last N]             STAR parts and question types with the lowest mean score
  offer OFFERS.json           job offers on one scale: cash and stock apart, what is not stated, deadlines

Data lives in CAREERWRIGHT_HOME (default ~/.careerwright). Exit 2 is a usage or
validation error.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

STAGES = ["wishlist", "applied", "screen", "interview", "offer", "accepted", "rejected", "withdrawn", "archived"]
CLOSED = {"accepted", "rejected", "withdrawn", "archived"}
FOLLOW_UP_DAYS = {"applied": 7, "screen": 5, "interview": 3, "offer": 2}

STOP = set("""a about above after all also an and any are as at be been being both but by can could did do does
doing each etc for from had has have having how if in into is it its just may more most must no nor not of on one
or other our ours out over own per plus same should so some such than that the their them then there these they
this those through to too under up us very was we well were what when where which while who whom why will with
within would you your yours able across along among around ability strong experience experienced years year work
working team teams role job company candidate candidates including include includes new using use used like
preferred required requirements responsibilities qualifications skills skill plus bonus great good excellent
knowledge understanding familiarity proven demonstrated ideal looking join help build building make ensure
day days time based within across multiple various related relevant e.g i.e""".split())

ROLE_WORDS = set("""senior junior staff principal lead head chief director manager engineer engineers engineering
developer developers software backend frontend full stack fullstack platform remote hybrid onsite architect
requirements responsibilities about benefits we you our""".split())

TECH_RE =re.compile(r"\.?[A-Za-z][A-Za-z0-9+#.\-/]*[A-Za-z0-9+#]|[A-Za-z]")


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def home():
    return Path(os.environ.get("CAREERWRIGHT_HOME") or Path.home() / ".careerwright")


def read_text(path):
    p = Path(path)
    if not p.exists():
        die(f"no such file: {path}")
    if p.suffix.lower() == ".docx":
        return docx_text(p)[0]
    if p.suffix.lower() == ".json":
        try:
            return render_md(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            die(f"{path}: bad JSON: {e}")
    return p.read_text(encoding="utf-8", errors="replace")


def docx_text(p):
    """Return (text, info) from a .docx: paragraphs joined by newlines, plus table and column counts."""
    try:
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError):
        die(f"{p}: not a readable .docx")
    info = {
        "tables": len(re.findall(r"<w:tbl>", xml)),
        "columns": max([int(n) for n in re.findall(r'<w:cols [^>]*w:num="(\d+)"', xml)] or [1]),
        "text_boxes": len(re.findall(r"<w:txbxContent", xml)),
    }
    paras = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        runs = re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", para)
        paras.append("".join(runs))
    text = "\n".join(paras)
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'")):
        text = text.replace(a, b)
    return text, info


# ---------- keywords ----------

def terms(text):
    words = [w.rstrip(".-/").lstrip("-/").lower() for w in TECH_RE.findall(text)]
    words = [w for w in words if w and w not in STOP and not w.isdigit() and len(w) > 1]
    uni = Counter(words)
    bi = Counter(f"{a} {b}" for a, b in zip(words, words[1:]))
    return uni, bi


def tools(text):
    """Named technologies: tokens with + # or a dot, acronyms, CamelCase, or capitalised mid-sentence."""
    found = Counter()
    for line in text.splitlines():
        for i, m in enumerate(TECH_RE.finditer(line)):
            w = m.group(0).rstrip(".-/")
            prev = line[: m.start()].rstrip()
            mid = i > 0 and prev and prev[-1] not in ".:!?-"
            if re.search(r"[+#]|^\.\w|\w\.\w", w) or re.fullmatch(r"[A-Z]{2,}s?|[A-Z][a-z]+[A-Z]\w*", w) or (mid and w[0].isupper()):
                if w.lower() not in STOP and w.lower() not in ROLE_WORDS:
                    found[w.lower()] += 1
    return found


def cmd_keywords(a):
    posting = read_text(a.posting)
    resume = read_text(a.resume).lower()
    uni, bi = terms(posting)
    cand = [(t, n) for t, n in bi.items() if n >= 3]
    cand += [(t, uni[t] or n) for t, n in tools(posting).items()]
    cand += [(t, n) for t, n in uni.items() if n >= a.min_count]
    seen, rows = set(), []
    for t, n in sorted(cand, key=lambda x: (-x[1], x[0])):
        if t in seen:
            continue
        seen.add(t)
        hit = re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", resume) is not None
        rows.append({"term": t, "count": n, "in_resume": hit})
    rows = rows[: a.top]
    have = [r for r in rows if r["in_resume"]]
    cover = round(100 * len(have) / len(rows)) if rows else 0
    if a.json:
        print(json.dumps({"coverage": cover, "terms": rows}, indent=2))
        return
    print(f"coverage: {cover}% of {len(rows)} posting terms appear in the resume")
    print("missing (add only where true):")
    for r in rows:
        if not r["in_resume"]:
            print(f"  - {r['term']} (x{r['count']})")
    print("present: " + ", ".join(r["term"] for r in have))


# ---------- lint ----------

SECTIONS = {
    "experience": r"experience|employment|work history|professional history",
    "education": r"education|degrees?",
    "skills": r"skills|technologies|technical",
}


def lint_resume(path):
    p = Path(path)
    info = {"tables": 0, "columns": 1, "text_boxes": 0}
    if p.suffix.lower() == ".docx":
        text, info = docx_text(p)
    else:
        text = read_text(path)
        info["tables"] = len(re.findall(r"^\s*\|.*\|\s*$\n^\s*\|[\s:|-]+\|\s*$", text, flags=re.M))
    issues = []

    def add(level, msg):
        issues.append({"level": level, "msg": msg})

    if info["tables"]:
        add("error", f"{info['tables']} table(s): many ATS parsers read tables cell by cell and scramble the order")
    if info["columns"] > 1:
        add("error", f"{info['columns']}-column layout: parsers interleave the columns; use one column")
    if info["text_boxes"]:
        add("error", f"{info['text_boxes']} text box(es): parsers often skip text boxes")
    low = text.lower()
    heads = [l.strip("#*: ").lower() for l in text.splitlines() if l.strip() and len(l.strip()) < 40]
    for name, pat in SECTIONS.items():
        if not any(re.fullmatch(r"(?:" + pat + r")(?: .*)?", h) for h in heads):
            add("warn", f"no '{name}' heading found; use a plain standard heading")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        add("error", "no email address")
    if not re.search(r"\+?\d[\d\s().-]{8,}\d", text):
        add("warn", "no phone number")
    words = len(re.findall(r"\w+", text))
    if words > 1100:
        add("warn", f"{words} words: about two pages is the usual ceiling")
    if words < 150:
        add("warn", f"only {words} words of text: is it a scan or an image? ATS cannot read images")
    if re.search(r"\b(I|me|my)\b", text):
        add("info", "first-person pronouns; resume bullets usually drop them")
    long = [l for l in text.splitlines() if l.strip().startswith(("-", "*", "•")) and len(l.split()) > 40]
    if long:
        add("info", f"{len(long)} bullet(s) over 40 words; split or cut")
    if re.search(r"[←-⇿☀-➿\U0001F300-\U0001FAFF]", text):
        add("warn", "symbols or emoji; some parsers drop or garble them")
    if not re.search(r"(19|20)\d\d", low):
        add("warn", "no years found; give dates for each role")
    return issues


def cmd_lint(a):
    issues = lint_resume(a.resume)
    if a.json:
        print(json.dumps(issues, indent=2))
    else:
        for i in issues:
            print(f"{i['level']}: {i['msg']}")
        if not issues:
            print("ok: no ATS problems found")
    sys.exit(1 if any(i["level"] == "error" for i in issues) else 0)


# ---------- render ----------

def _dates(x):
    s, e = x.get("startDate", ""), x.get("endDate", "") or ("Present" if x.get("startDate") else "")
    return f"{s[:7]} to {e[:7]}" if s else e


def render_md(r):
    b = r.get("basics", {})
    out = [f"# {b.get('name', 'Name')}"]
    if b.get("label"):
        out.append(b["label"])
    loc = b.get("location", {})
    contact = [b.get("email"), b.get("phone"), ", ".join(x for x in (loc.get("city"), loc.get("region")) if x), b.get("url")]
    contact += [p.get("url") for p in b.get("profiles", []) if p.get("url")]
    out.append(" | ".join(c for c in contact if c))
    if b.get("summary"):
        out += ["", "## Summary", b["summary"]]
    if r.get("skills"):
        out += ["", "## Skills"]
        for s in r["skills"]:
            out.append(f"- {s.get('name', '')}: {', '.join(s.get('keywords', []))}".rstrip(": "))
    if r.get("work"):
        out += ["", "## Experience"]
        for w in r["work"]:
            out += ["", f"### {w.get('position', '')}, {w.get('name', '')}", _dates(w)]
            if w.get("summary"):
                out.append(w["summary"])
            out += [f"- {h}" for h in w.get("highlights", [])]
    if r.get("projects"):
        out += ["", "## Projects"]
        for p in r["projects"]:
            out.append(f"- {p.get('name', '')}: {p.get('description', '')}".rstrip(": "))
    if r.get("education"):
        out += ["", "## Education"]
        for e in r["education"]:
            deg = " ".join(x for x in (e.get("studyType"), e.get("area")) if x)
            out.append(f"- {deg}, {e.get('institution', '')} {_dates(e)}".strip())
    for key, head in (("certificates", "Certificates"), ("languages", "Languages")):
        if r.get(key):
            out += ["", f"## {head}"]
            out += [f"- {x.get('name') or x.get('language', '')} {x.get('fluency', '') or x.get('issuer', '')}".strip() for x in r[key]]
    return "\n".join(out) + "\n"


def cmd_render(a):
    try:
        r = json.loads(Path(a.resume).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        die(f"{a.resume}: {e}")
    if not isinstance(r, dict) or "basics" not in r:
        die("not a JSON Resume (no 'basics')")
    md = render_md(r)
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8", newline="\n")
        print(f"wrote {a.out}")
    else:
        sys.stdout.write(md)


# ---------- tracker ----------

def tracker_path(a):
    return Path(a.file) if a.file else home() / "applications.json"


def load(path):
    if not path.exists():
        return {"applications": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:  # not JSON, or not UTF-8
        die(f"{path}: bad JSON: {e}")
    apps = data.get("applications") if isinstance(data, dict) else None
    if not isinstance(apps, list) or not all(isinstance(x, dict) for x in apps):
        die(f"{path}: not a tracker file")
    return data


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def today(a):
    return dt.date.fromisoformat(a.today) if getattr(a, "today", None) else dt.date.today()


def next_id(apps):
    return max([x["id"] for x in apps] or [0]) + 1


def follow_up(stage, day):
    n = FOLLOW_UP_DAYS.get(stage)
    return (day + dt.timedelta(days=n)).isoformat() if n else None


def find(apps, key):
    for x in apps:
        if str(x["id"]) == str(key):
            return x
    die(f"no application {key}")


def cmd_track(a):
    path = tracker_path(a)
    data = load(path)
    apps = data["applications"]
    day = today(a)
    if a.follow_up:
        try:
            a.follow_up = dt.date.fromisoformat(a.follow_up).isoformat()
        except ValueError:
            die(f"--follow-up is no date: {a.follow_up} (write 2027-06-30)")
    if a.action == "add":
        if not a.company or not a.title:
            die("add needs --company and --title")
        if a.link and any(x.get("link") == a.link for x in apps):
            die(f"already tracked: {a.link}")
        stage = a.stage or "wishlist"
        x = {"id": next_id(apps), "company": a.company, "title": a.title, "link": a.link or "", "stage": stage,
             "created": day.isoformat(), "updated": day.isoformat(), "follow_up": a.follow_up or follow_up(stage, day),
             "history": [{"date": day.isoformat(), "stage": stage, "note": a.note or ""}]}
        apps.append(x)
        save(path, data)
        print(f"added #{x['id']} {x['company']}: {x['title']} ({stage})")
    elif a.action == "move":
        if not a.id or not a.stage:
            die("move needs an id and --stage")
        x = find(apps, a.id)
        x["stage"], x["updated"] = a.stage, day.isoformat()
        x["follow_up"] = a.follow_up or follow_up(a.stage, day)
        x["history"].append({"date": day.isoformat(), "stage": a.stage, "note": a.note or ""})
        save(path, data)
        print(f"#{x['id']} {x['company']} -> {a.stage}" + (f", follow up {x['follow_up']}" if x["follow_up"] else ""))
    elif a.action == "list":
        rows = [x for x in apps if (not a.stage or x["stage"] == a.stage) and (a.all or x["stage"] not in CLOSED)]
        if a.json:
            print(json.dumps(rows, indent=2))
            return
        counts = Counter(x["stage"] for x in apps)
        print(" ".join(f"{s}:{counts[s]}" for s in STAGES if counts[s]) or "no applications")
        for x in sorted(rows, key=lambda x: (STAGES.index(x["stage"]), x["id"])):
            print(f"#{x['id']:<3} {x['stage']:<9} {x['company']}: {x['title']}" + (f"  (follow up {x['follow_up']})" if x.get("follow_up") else ""))
    elif a.action == "due":
        horizon = day + dt.timedelta(days=a.days)
        for x in apps:  # 0.3.1 took any text for a date; one such entry must not stop the list
            for k in ("follow_up", "updated"):
                try:
                    if x.get(k) or k == "updated":
                        dt.date.fromisoformat(x.get(k))
                except (TypeError, ValueError):
                    print(f"#{x.get('id')} {x.get('company')}: {k} is no date: {x.get(k)}; set it again with track move {x.get('id')} --stage {x.get('stage')} --follow-up DATE", file=sys.stderr)
                    x[k] = None if k == "follow_up" else day.isoformat()
        rows = [x for x in apps if x["stage"] not in CLOSED and x.get("follow_up") and dt.date.fromisoformat(x["follow_up"]) <= horizon]
        # a closed one is listed only for a date the person gave it: when to try again, a start date
        again = [x for x in apps if x["stage"] in CLOSED and x.get("follow_up") and dt.date.fromisoformat(x["follow_up"]) <= horizon]
        stale = [x for x in apps if x["stage"] == "wishlist" and (day - dt.date.fromisoformat(x["updated"])).days >= a.stale]
        if a.json:
            print(json.dumps({"due": rows, "closed_with_date": again, "stale_wishlist": stale}, indent=2))
            return
        for x in sorted(rows, key=lambda x: x["follow_up"]):
            late = (day - dt.date.fromisoformat(x["follow_up"])).days
            when = f"{late} day(s) late" if late > 0 else ("today" if late == 0 else x["follow_up"])
            print(f"follow up #{x['id']} {x['company']}: {x['title']} ({x['stage']}), {when}")
        for x in sorted(again, key=lambda x: x["follow_up"]):
            what = {"rejected": "try again", "withdrawn": "try again"}.get(x["stage"], "date set")
            print(f"{what} #{x['id']} {x['company']}: {x['title']} ({x['stage']}), {x['follow_up']}")
        for x in stale:
            print(f"stale wishlist #{x['id']} {x['company']}: {x['title']}, untouched {(day - dt.date.fromisoformat(x['updated'])).days} days: apply or archive")
        if not rows and not stale and not again:
            print("nothing due")
    elif a.action == "import-leads":
        if not a.id:
            die("import-leads needs a leads markdown file")
        if not Path(a.id).exists():
            die(f"no such file: {a.id}")
        text = Path(a.id).read_text(encoding="utf-8", errors="replace")
        added = 0
        for m in re.finditer(r"^\*\*(.+?)\s+[—-]\s+(.+?)\*\*(.*)$", text, flags=re.M):
            company, title, rest = m.group(1).strip(), m.group(2).strip(), m.group(3)
            link = (re.search(r"https?://\S+", rest) or [""])[0]
            status = (re.search(r"status:\s*([\w-]+)", rest) or [None, ""])[1].lower()
            if status in ("rejected", "closed", "dead", "passed", "skip", "skipped"):
                continue
            if any((link and x.get("link") == link) or (x["company"], x["title"]) == (company, title) for x in apps):
                continue
            x = {"id": next_id(apps), "company": company, "title": title, "link": link, "stage": "wishlist",
                 "created": day.isoformat(), "updated": day.isoformat(), "follow_up": None,
                 "history": [{"date": day.isoformat(), "stage": "wishlist", "note": "imported from leads"}]}
            apps.append(x)
            added += 1
        save(path, data)
        print(f"imported {added} lead(s) into {path}")


# ---------- interview ----------

BEHAVIOURAL = [
    ("conflict", "Tell me about a time you disagreed with a teammate or manager on a technical decision. What happened?"),
    ("failure", "Tell me about a project that failed or slipped. What was your part, and what did you change afterwards?"),
    ("ownership", "Tell me about a time you took on a problem nobody owned. How did you get it done?"),
    ("influence", "Tell me about a time you changed how a team worked without being their manager. How?"),
    ("ambiguity", "Tell me about a time the requirements were unclear. How did you decide what to build?"),
    ("mentoring", "Tell me about someone you helped grow. What did you do, and what came of it?"),
    ("pressure", "Tell me about a production incident you handled. What did you do in the first hour?"),
    ("tradeoff", "Tell me about a time you chose speed over quality, or the other way round. Would you choose the same again?"),
]

# The question most interviews open with. It asks for no story, so the STAR parts do not fit it: score --type opener reads
# it by four parts of its own. Michael Thompson, Shy by Design, ch. 2 and 5 names it as the one to have ready.
OPENER = ("opener", "Tell me about yourself. What do you do now, what have you done that matters for this job, and why do you want it?")
OPENER_NOW = re.compile(r"\b(?:I['’]?m|I am|my name is|I['’]ve been|I have been|currently|right now|at the moment|these days|years?\b.{0,20}\bexperience"
                        r"|I (?:now |mostly |mainly |also )?(?:work|lead|run|manage|own|build|study|teach|design|do|drive|cook|sell|make|write|support|handle|train|supervise|oversee|coordinate|look after|care for|take care|help|fix|repair|serve))\b", re.I)
OPENER_PAST = re.compile(r"\bI(?:['’]ve| have)(?: \w+ly| also| been)? (?:\w+ed|\w+ing|built|led|run|written|spent|taught|grown|held|made|done)\b"
                         r"|\byears?\b.{0,20}\bexperience|\bgraduated\b|\bcompleted\b"
                         r"|\bbefore (?:that|this)\b|\bpreviously\b|\bI (?:spent|did|was (?:an?|at|in|with|the)|began|started)\b", re.I)
# Set phrases only: people of other trades end in words of their own ("That's why I applied"), and "the perfect fit for her house"
# is no reason. So the words it goes by are printed, and --why gives the reader of the answer the last word.
OPENER_AHEAD = re.compile(
    r"\b(?:looking for (?:a|an|my|roles?|opportunit\w+|work|startup|somewhere)|(?:am|now|['’]m|currently) looking (?:for|to)|looks? forward to|looking forward to"
    r"|(?:['’]m|am) excited (?:about|to|by)|excites me about (?:this|the|your|working|joining)"
    r"|(?:interested in|(?:keen|eager) (?:on|to)) (?:this|your|join\w*|mov\w*|enter\w*|begin|start|contribut\w+|work(?:ing)? (?:at|with|for)|roles?|opportunit\w+|bring\w*|apply\w*)"
    r"|my next (?:step|role|chapter|challenge|move)(?! (?:at|as|was|came))|next step in my career|target(?:ing)? (?:\S+ ){0,3}roles?"
    r"|(?<!during )(?<!in )(?:this (?:\S+ ){0,4}(?:role|position|job|opportunity|internship)|the (?:\S+ ){1,4}(?:role|position))(?! (?:I|was|involved)\b)|now seeking|(?:perfect|strong|good|great) fit|pull(?:s|ed) me to(?:wards?)?"
    r"|your (?:\S+ )?(?:team|company|mission|product|role|organi[sz]ation|platform)|join(?:ing)? (?:your|the team|you)|work(?:ing)? here|asset to|aligns? (?:\w+ ){0,2}with (?:my|your|this|the)"
    r"|I(?: would|['’]d) (?:like|love) to|I (?:now )?want to|hop(?:e|ing) to|my goal|why I(?:['’]m| am) here|if you hire me|drew me to|attracted (?:me )?to|appeals to me)\b", re.I)

# Question ids whose text also asks for a look back (what changed afterwards, would you choose the same
# again). The STAR parts alone score an answer that skips that half as complete. Idea from the MIT-licensed
# Awesome-Automation-Robotics-Interview-QA behavioural answer frameworks, which close on the process change
# made afterwards (harvestwright: ishandutta2007-awesome-automation-robotics-interview-qa); written fresh.
LOOKBACK_ASKED = {"failure", "tradeoff"}
LOOKBACK_RE = re.compile(
    r"\b(learn(ed|t)|taught (me|us)|lessons?|takeaway|took (from|away)|in hindsight|looking back|in retrospect|since then|from then on"
    r"|ever since|these days|today|now|next time|differently|would|should|i['’]d|we['’]d|(choice|call|way|it) again|again,? i"
    r"|afterwards?|after that)\b",
    re.I)


def cmd_interview(a):
    role = a.role or "the role"
    qs = []
    posting_terms = []
    if a.posting:
        posting_terms = [t for t, _ in tools(read_text(a.posting)).most_common(a.tech)]
    qs += BEHAVIOURAL[: a.count]
    for t in posting_terms:
        slug = re.sub(r'[^a-z0-9]+', '-', t.replace('#', 'sharp').replace('+', 'plus').replace('.', 'dot')).strip('-')
        qs.append((f"tech-{slug}", f"The posting stresses {t}. Walk me through the hardest thing you have built or fixed with {t}. What did you do yourself?"))
    if a.focus_weak:
        qs = focus_weak(qs, a.count)
    elif a.count > 0:
        qs.insert(0, OPENER)
    out = []
    for key, q in qs:
        if key == "opener":
            out.append({
                "id": key, "kind": "text", "title": "Mock interview: the opening question", "question": q,
                "background": f"Mock interview for {role}. Answer as you would out loud, in one to two minutes (130 to 250 words). No story is asked for: now, before, why this job.",
                "why": "Most interviews open with it, so it is the one answer to have ready. It is read for those three parts and one number, not for the STAR shape.",
                "guess": {"text": "What you do now in one line, the one or two things behind you that match this job, one of them with a number, and why this job is the next step.",
                          "why": "An outline, not an answer: the facts have to be yours.", "confidence": "low"},
            })
            continue
        out.append({
            "id": key[:60],
            "kind": "text",
            "title": f"Mock interview: {key.replace('-', ' ').replace('tech ', '', 1)}"[:80],
            "question": q,
            "background": f"Mock interview for {role}. Answer as you would out loud, in the STAR shape: Situation, Task, Action, Result. Two minutes spoken is about 250 words.",
            "why": "Your written answer gets scored for STAR shape, specifics and numbers, and comes back with a tighter version to rehearse aloud.",
            "guess": {"text": "Situation in one line, your own action in three or four specific steps, a measured result, and what you would do differently.",
                      "why": "The STAR outline, not an answer: the story has to be yours.", "confidence": "low"},
        })
    data = {"questions": out}
    if a.out:
        Path(a.out).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {len(out)} question(s) to {a.out}; add them with: ask.py add <set> {a.out}")
    else:
        print(json.dumps(data, indent=2))


# "I" with one of these tells how things stood; any other "I" + verb is taken for something the person did.
NO_ACTION = set("""was were am be been being had have having need needed want wanted know knew think thought feel felt like
liked love loved joined believe believed remember remembered realized realised noticed saw heard got understand understood could
would should can did didn do don never always still often usually hope hoped expected faced may might will learned learnt became
spent see saw found haven hadn wasn couldn wouldn isn aren value valued enjoy enjoyed admire expect prefer preferred appreciate
appreciated suspected assumed wondered agreed disagreed lacked lack struggled failed lost underestimated graduated majored aim tend
now once""".split())


def own_actions(text):
    """Where the person says what they did: the word count before each "I built", "I called"."""
    return [len(text[: m.start()].split()) for m in re.finditer(r"\b[Ii]:? (?:\(?1[.)] )?(?:(?:\w+ly|then|also|first) )?([a-z]+)(?: (at|for|as|in)\b)?", text)
            if m[1] not in NO_ACTION and not (m[1] == "worked" and m[2])]


def before_action(text):
    """Share of the words that stand before the first thing the person says they did (1.0: there is none)."""
    return (own_actions(text) or [len(text.split())])[0] / max(1, len(text.split()))


# "I cut it by 40%" is a step and an outcome in one
OUTCOME_RE = re.compile(r"\b[Ii] (?:\w+ly )?(?:cut|reduced|increased|raised|improved|saved|lowered|grew|won|earned|sold|shipped|delivered|finished|passed|hit)\b"
                        r"|\b(?:which|so|and) (?:that )?(?:it |we |they )?(?:cut|reduced|increased|raised|improved|saved|lowered|dropped|fell|grew|rose)\b"
                        r"|\b(?:down|up) (?:to|by|from)\b|\bfrom \S*\d.{0,25}? to \S*\d")


def has_result(text):
    """A number in one of the last three sentences before the look back, unless the sentence only tells a step ("I ran 12 tests")."""
    end = re.split(r"(?<=[.!?])\s+", text.strip())
    for _ in range(3):
        if len(end) > 3 and LOOKBACK_RE.search(end[-1]) and not re.search(r"\d", end[-1]):
            end.pop()
    return any(re.search(r"\d", s) and (OUTCOME_RE.search(s) or not own_actions(s)) for s in end[-3:])


def score_star(text, qtype=None):
    """Rough STAR rubric for an answer: which parts are present, specifics, length.
    qtype: the question id; for one that asks for a look back, a missing one is noted (the score stays 0-4)."""
    low = text.lower()
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    parts = {
        "situation": bool(re.search(r"\b(when|at [A-Z]?\w+|we were|the team|our|in 20\d\d|last year)\b", low)),
        "task": bool(re.search(r"\b(needed to|had to|goal|my job|responsible|asked to|task)\b", low)),
        "action": len(own_actions(text)) >= 2,
        "result": has_result(text),
    }
    words = len(text.split())
    notes = [f"missing {k}" for k, v in parts.items() if not v]
    if words < 120:
        notes.append(f"short ({words} words): add the specifics")
    if words > 400:
        notes.append(f"long ({words} words): cut to about 250")
    if len(re.findall(r"\bwe\b", low)) > 2 * max(1, len(re.findall(r"\bi\b", low))):
        notes.append("mostly 'we': say what you did")
    if words >= 60 and before_action(text) > 0.5:
        notes.append("late start: more than half goes by before you do something; cut the situation to a line or two and spend the words on your steps")
    # Look only at the close: a look back ends the story, and "I learned from the logs" mid-answer is not one.
    reflection = bool(LOOKBACK_RE.search(" ".join(sentences[-2:])))
    if qtype in LOOKBACK_ASKED and not reflection:
        notes.append("no look back: the question asks what you changed afterwards or would choose again; end on one line about it")
    return {"parts": parts, "words": words, "score": sum(parts.values()), "reflection": reflection, "notes": notes}


def score_opener(text, why=None):
    """Rough check of "tell me about yourself": now, before, one number beyond the years, why this job. The last one is a guess
    from set phrases in the second half, shown with the words it goes by; why ("yes" or "no") is the answer of who read it."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    numbers = [m for m in re.finditer(r"\d[\d,.]*", text) if not re.match(r"\s*\+?\s*(?:years?|yrs?|months?|th|st|nd|rd)\b", text[m.end():], re.I)
               and not re.fullmatch(r"(?:19|20)\d\d[.,]?", m[0])]
    half = sentences[len(sentences) // 2:]
    found = next((x for x in reversed(half) if OPENER_AHEAD.search(x)), None)
    shown = " ".join((found or sentences[-1]).split())
    shown = shown if len(shown) <= 200 else shown[:200].rsplit(" ", 1)[0] + " ..."
    parts = {
        "now": bool(OPENER_NOW.search(" ".join(sentences[:3]))),
        "before": bool(own_actions(text) or OPENER_PAST.search(text)),
        "number": bool(numbers),
        "why this job": bool(found) if why is None else why == "yes",
    }
    words = len(text.split())
    say = {"now": "no line at the start on what you do now", "before": "nothing you have done is named",
           "number": "no number beyond the years of experience: give one thing you did its size",
           "why this job": "the end does not say why you want this job; close on that"}
    notes = [say[k] for k, v in parts.items() if not v and not (k == "why this job" and why is None and words)]
    if why is None and found:
        notes.append(f'why this job: guessed from "{shown}". If that gives no reason for this job, score again with --why no')
    elif why is None and words:
        notes.append(f'why this job: no set phrase for it in the second half, which ends "{shown}". If that does say why, score again with --why yes; if not, close on it')
    if words < 60:
        notes.append(f"short ({words} words): one to two minutes is about 130 to 250")
    if words > 300:
        notes.append(f"long ({words} words): over two minutes spoken; keep what matches the posting")
    return {"parts": parts, "words": words, "score": sum(parts.values()), "reflection": None, "notes": notes}


# ---------- practice log ----------
# Idea: awesome-llm-apps adk_career_coach_agent_memory (Apache-2.0), written fresh.
# Keep facts about the person (scored answers), not the coach's output, and read
# them back before the next practice.

def practice_path():
    return home() / "practice.jsonl"


def load_practice(last=None):
    p = practice_path()
    if not p.exists():
        return []
    rows, unread = [], 0
    try:
        lines = p.read_text(encoding="utf-8-sig").split("\n")
    except UnicodeDecodeError as e:
        die(f"{p}: not UTF-8: {e}")
    for line in lines:
        if line.strip():
            try:
                r = json.loads(line)
                if any(isinstance(v, bool) for v in [r.get("total")] + list((r.get("star_part_scores") or {}).values())):
                    continue
                total = float(r.get("total", 0))
                part_vals = [float(v) for v in (r.get("star_part_scores") or {}).values()]
                if not 0 <= total <= 4 or not all(0 <= v <= 1 for v in part_vals):
                    continue  # also rejects NaN and infinities
                if not isinstance(r.get("question_type"), (str, type(None))):
                    continue
            except json.JSONDecodeError:
                unread += 1
                continue
            except (ValueError, TypeError, AttributeError, ArithmeticError):
                continue
            rows.append(r)
    if unread:
        print(f"warning: {unread} line(s) of {p} cannot be read and were left out", file=sys.stderr)
    return rows[-last:] if last else rows


def weak_ranking(rows):
    """Mean score per STAR part (0-1) and per question type (total 0-4), lowest first."""
    parts, types = {}, {}
    for r in rows:
        for k, v in (r.get("star_part_scores") or {}).items():
            parts.setdefault(k, []).append(float(v))
        types.setdefault(r.get("question_type") or "general", []).append(float(r.get("total", 0)))

    def mean(d):
        return sorted(((k, round(sum(v) / len(v), 2), len(v)) for k, v in d.items()), key=lambda x: (x[1], x[0]))
    return mean(parts), mean(types)


def focus_weak(qs, count):
    """Put a question of the weakest logged question type first."""
    rows = load_practice()
    if not rows or count <= 0:
        return qs
    _, types = weak_ranking(rows)
    have = {k for k, _ in qs}
    known = dict([OPENER, *BEHAVIOURAL])
    for t, _, _ in types:
        if t in have:
            return [q for q in qs if q[0] == t] + [q for q in qs if q[0] != t]
        if t in known:
            return [(t, known[t])] + qs[: max(0, count - 1)] + qs[count:]
    print("note: no logged question type matches these questions; order unchanged", file=sys.stderr)
    return qs


def cmd_weak(a):
    if a.last is not None and a.last < 1:
        die("--last must be 1 or more")
    rows = load_practice(a.last)
    if not rows:
        if a.json:
            print(json.dumps({"answers": 0, "star_parts": [], "question_types": []}))
        else:
            print("no practice logged")
        return
    parts, types = weak_ranking(rows)
    if a.json:
        print(json.dumps({"answers": len(rows),
                          "star_parts": [{"part": k, "mean": m, "n": n} for k, m, n in parts],
                          "question_types": [{"type": k, "mean": m, "n": n} for k, m, n in types]}, indent=2))
        return
    print(f"{len(rows)} logged answer(s), weakest first")
    print("STAR parts (mean 0-1):")
    for k, m, n in parts:
        print(f"  {k}: {m} ({n})")
    print("question types (mean total 0-4):")
    for k, m, n in types:
        print(f"  {k}: {m} ({n})")


def cmd_score(a):
    opener = a.type == "opener"
    if a.why and not opener:
        die("--why belongs to --type opener")
    res = score_opener(read_text(a.answer), a.why) if opener else score_star(read_text(a.answer), a.type)
    if a.log:
        if a.type and not opener and a.type not in dict(BEHAVIOURAL) and not a.type.startswith("tech-"):
            print(f"warning: '{a.type}' is not a known question id (use an id from cr.py interview)", file=sys.stderr)
        row = {"date": dt.date.today().isoformat(), "app_id": a.app, "question_type": a.type or "general",
               "star_part_scores": {} if opener else {k: int(v) for k, v in res["parts"].items()}, "total": res["score"]}
        p = practice_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        load_practice()  # says so, or stops, when the log is damaged
        with p.open("ab+") as f:
            if f.tell():
                f.seek(-1, 2)
                if f.read(1) != b"\n":  # an editor or a cut left the last line without an end
                    f.write(b"\n")
            f.write((json.dumps(row) + "\n").encode("utf-8"))
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"{'opener' if opener else 'STAR'} {res['score']}/4, {res['words']} words")
        for n in res["notes"]:
            print(f"  - {n}")


# ---------- offers ----------
# From Gayle Laakmann McDowell, Cracking the Coding Interview, 6th ed. (ch. VIII): compare the whole package, not the salary.
# She spreads signing bonus and stock over three years; here the grant follows its vesting and stock is never added in silence.

OFFER_KEYS = {"company", "title", "salary", "bonus", "signing", "relocation_cash", "match", "health", "stock", "decide_by", "written", "repay", "currency"}
STOCK_KEYS = {"value", "vest", "kind"}
OFFER_EXAMPLE = {"offers": [
    {"company": "Example Co", "salary": 150000, "bonus": "10%", "signing": 20000, "repay": "all of it within 12 months", "match": 6000, "health": 2400,
     "stock": {"kind": "shares", "value": 120000, "vest": [25, 25, 25, 25]}, "written": True, "decide_by": "2027-03-12"},
    {"company": "Sample Ltd", "salary": 165000, "bonus": 0, "stock": {"kind": "options", "value": 200000}}]}


def _money(x, what):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x < 1e15:
        die(f"{what}: a number of 0 or more, not {json.dumps(x)}")
    return float(x)


def read_offer(o, i, years):
    if not isinstance(o, dict) or not isinstance(o.get("company"), str) or not o["company"].strip():
        die(f"offer {i}: needs a company name")
    who = o["company"].strip()
    bad = sorted(set(o) - OFFER_KEYS)
    if bad:
        die(f"{who}: unknown {', '.join(bad)}; known are {', '.join(sorted(OFFER_KEYS))}")
    if "salary" not in o:
        die(f"{who}: needs a yearly salary")
    salary = _money(o["salary"], f"{who}, salary")
    if 0 < salary < 1000:
        die(f"{who}, salary: {salary:g} is no yearly amount; write it out in full (an hourly rate: times the hours you will be paid for in a year)")
    ask, bonus, pct = [], 0.0, 0.0
    if o.get("bonus") is None:
        ask.append("the yearly bonus: the target, and what was paid in the last years")
    elif isinstance(o["bonus"], str):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*%\s*", o["bonus"])
        if not m:
            die(f"{who}, bonus: a yearly amount or a share of the salary such as \"10%\", not {json.dumps(o['bonus'])}")
        pct = float(m[1]) / 100
        bonus = salary * pct
    else:
        bonus = _money(o["bonus"], f"{who}, bonus")
        if 0 < bonus <= 100:
            die(f"{who}, bonus: {bonus:g} a year? For a share of the salary write \"{bonus * 100 if bonus < 1 else bonus:g}%\"")
    signing = o.get("signing") or 0
    signing = [_money(x, f"{who}, signing") for x in signing] if isinstance(signing, list) else [_money(signing, f"{who}, signing")]
    unpaid = sum(signing[years:])  # parts that fall due after the years compared
    if sum(signing) and not o.get("repay"):
        ask.append("whether the signing bonus is paid back when you leave, and until when")
    once = _money(o.get("relocation_cash") or 0, f"{who}, relocation_cash")
    yearly = salary + _money(o.get("match") or 0, f"{who}, match") - _money(o.get("health") or 0, f"{who}, health")
    if o.get("match") is None:
        ask.append("what they pay into the retirement plan")
    if o.get("health") is None:
        ask.append("what health insurance takes out of your pay")
    stock, vest, value, kind = o.get("stock"), [], 0.0, ""
    if stock:
        if not isinstance(stock, dict) or set(stock) - STOCK_KEYS or "value" not in stock:
            die(f"{who}, stock: an object with value (the whole grant), vest (percent for each year) and kind (shares or options)")
        value, kind = _money(stock["value"], f"{who}, stock value"), str(stock.get("kind") or "").strip().lower()
        kind = {"rsu": "shares", "rsus": "shares", "share": "shares", "option": "options", "iso": "options", "nso": "options"}.get(kind, kind)
        if stock.get("vest") is None:
            ask.append("the vesting schedule: how much of the grant in each year, and any cliff. Taken here as 25% a year")
            vest = [25.0] * 4
        else:
            if not isinstance(stock["vest"], list) or not stock["vest"]:
                die(f"{who}, vest: percent for each year, such as [25, 25, 25, 25]")
            vest = [_money(x, f"{who}, vest") for x in stock["vest"]]
            if abs(sum(vest) - 100) > 0.5:
                die(f"{who}, vest: the years add up to {sum(vest):g}%, not 100%")
        if kind not in ("shares", "options"):
            ask.append("whether the stock is shares or options")
        if kind == "options":
            ask.append("the strike price, the last valuation, the number of shares in all, and how long you may exercise after leaving")
        if len(vest) < years:
            ask.append(f"new grants after year {len(vest)}, when this one is used up")
    if o.get("written") not in (None, True, False):
        die(f"{who}, written: true or false, not {json.dumps(o['written'])}")
    if not o.get("written"):
        ask.append("the offer in writing")
    currency = o.get("currency")
    if currency is not None and not isinstance(currency, str):
        die(f"{who}, currency: a code such as \"USD\", not {json.dumps(currency)}")
    due = None
    if o.get("decide_by"):
        try:
            due = dt.date.fromisoformat(str(o["decide_by"]))
        except ValueError:
            die(f"{who}, decide_by is no date: {o['decide_by']} (write 2027-03-12)")
    else:
        ask.append("the date you have to decide by")
    rows = [{"year": y + 1, "cash": yearly + (signing[y] if y < len(signing) else 0) + (once if y == 0 else 0), "bonus": bonus,
             "stock": value * vest[y] / 100 if y < len(vest) else 0.0} for y in range(years)]
    mean = {k: sum(r[k] for r in rows) / years for k in ("cash", "bonus", "stock")}
    return {"company": who, "salary": salary, "bonus_share": pct, "years": rows, "mean": mean, "all": sum(mean.values()), "kind": kind,
            "decide_by": due.isoformat() if due else None, "repay": o.get("repay"), "ask": ask,
            "currency": (currency or "").strip().upper() or None, "signing_later": unpaid}


def cmd_offer(a):
    if a.example:
        print(json.dumps(OFFER_EXAMPLE, indent=2))
        return
    if not a.offers:
        die("name the offers file (--example prints one)")
    if not 1 <= a.years <= 10:
        die("--years takes 1 to 10")
    try:
        data = json.loads(Path(a.offers).read_text(encoding="utf-8-sig"))
    except OSError as e:
        die(f"cannot read {a.offers}: {e.strerror}")
    except ValueError as e:
        die(f"{a.offers}: bad JSON: {e}")
    rows = data.get("offers") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        die(f"{a.offers}: needs a list \"offers\" (--example prints one)")
    got = [read_offer(o, i + 1, a.years) for i, o in enumerate(rows)]
    coins = {g["currency"] for g in got}
    if len(coins) > 1:
        die(f"the offers are in different currencies ({', '.join(sorted(coins - {None}))}): convert them first"
            if None not in coins else "some offers name a currency and others none: give it for each")
    names = Counter(g["company"] for g in got)
    for i, g in enumerate(got):
        if names[g["company"]] > 1:
            g["company"] += f" ({i + 1})"
    sure = sorted(got, key=lambda g: -g["mean"]["cash"])
    total = sorted(got, key=lambda g: -g["all"])
    notes = []
    top, cash = total[0], max(got, key=lambda g: g["mean"]["cash"] + g["mean"]["bonus"])
    if top["mean"]["stock"] > cash["mean"]["stock"] and top is not cash:
        # the share of the stated stock value at which the two are level, both grants marked down alike
        gap = cash["mean"]["cash"] + cash["mean"]["bonus"] - top["mean"]["cash"] - top["mean"]["bonus"]
        level = gap / (top["mean"]["stock"] - cash["mean"]["stock"])
        notes.append(f"{top['company']} is ahead of {cash['company']} only through its stock, and only while stock is worth more than {level:.0%} of what they say it is")
    high = max(got, key=lambda g: g["salary"])
    if high is not top and high["salary"] > top["salary"]:
        notes.append(f"{high['company']} has the highest salary, and {top['company']} the larger package")
    for g in got:
        if g["signing_later"]:
            notes.append(f"{g['company']}: {g['signing_later']:,.0f} of the signing bonus comes after year {a.years} and is left out")
        if g["decide_by"] and g["decide_by"] < today(a).isoformat():
            notes.append(f"{g['company']}: the deadline {g['decide_by']} has passed; ask whether the offer still stands")
        first, last = g["years"][0], g["years"][-1]
        drop = first["cash"] - last["cash"]
        if drop > 0.05 * first["cash"]:
            notes.append(f"{g['company']}: the cash falls by {drop:,.0f} after the one-time payments")
        if g is not top:
            need = (top["all"] - g["all"]) / (1 + g["bonus_share"])
            if need >= 1:
                notes.append(f"{g['company']} would need {need:,.0f} more salary a year to equal {top['company']}, stock at its stated value")
    if a.json:
        print(json.dumps({"years": a.years, "offers": got, "by_cash": [g["company"] for g in sure], "by_all": [g["company"] for g in total], "notes": notes}, indent=2))
        return
    w = max(8, *(len(g["company"]) for g in got))
    print(f"a year, mean over {a.years} year(s), before tax")
    print(f"{'':<{w}} {'salary':>10} {'cash':>10} {'bonus':>10} {'stock':>10} {'all':>10}  decide by")
    for g in total:
        m = g["mean"]
        print(f"{g['company']:<{w}} {g['salary']:>10,.0f} {m['cash']:>10,.0f} {m['bonus']:>10,.0f} {m['stock']:>10,.0f} {g['all']:>10,.0f}  {g['decide_by'] or 'not stated'}")
    print("cash: salary, one-time payments and retirement match, less health premiums. bonus: the target, not promised. stock: their value, not sure.")
    for n in notes:
        print(f"- {n}")
    dated = sorted((g["decide_by"], g["company"]) for g in got if g["decide_by"] and g["decide_by"] >= today(a).isoformat())
    if dated and len(got) > 1:
        print(f"- first deadline: {dated[0][1]}, {dated[0][0]}")
    for g in total:
        if g["ask"]:
            print(f"ask {g['company']}:")
            for q in g["ask"]:
                print(f"  - {q}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="cr.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keywords", help="posting terms present in or missing from a resume")
    k.add_argument("posting"); k.add_argument("resume")
    k.add_argument("--top", type=int, default=30); k.add_argument("--min-count", type=int, default=2)
    k.add_argument("--json", action="store_true"); k.set_defaults(fn=cmd_keywords)
    l = sub.add_parser("lint", help="ATS-safety checks on a resume (.md, .txt, .docx)")
    l.add_argument("resume"); l.add_argument("--json", action="store_true"); l.set_defaults(fn=cmd_lint)
    r = sub.add_parser("render", help="JSON Resume to single-column markdown")
    r.add_argument("resume"); r.add_argument("--out"); r.set_defaults(fn=cmd_render)
    t = sub.add_parser("track", help="application tracker")
    t.add_argument("action", choices=["add", "move", "list", "due", "import-leads"])
    t.add_argument("id", nargs="?", help="application id (move) or leads file (import-leads)")
    t.add_argument("--company"); t.add_argument("--title"); t.add_argument("--link")
    t.add_argument("--stage", choices=STAGES); t.add_argument("--note"); t.add_argument("--follow-up")
    t.add_argument("--days", type=int, default=0); t.add_argument("--stale", type=int, default=14)
    t.add_argument("--all", action="store_true"); t.add_argument("--json", action="store_true")
    t.add_argument("--file", help="tracker JSON (default CAREERWRIGHT_HOME/applications.json)")
    t.add_argument("--today", help=argparse.SUPPRESS); t.set_defaults(fn=cmd_track)
    i = sub.add_parser("interview", help="STAR mock-interview questions for askwright")
    i.add_argument("--role"); i.add_argument("--posting"); i.add_argument("--count", type=int, default=5, help="behavioural questions, after the opening one (0: neither; with --focus-weak the weakest type comes first instead)")
    i.add_argument("--tech", type=int, default=2, help="questions on the posting's named technologies")
    i.add_argument("--focus-weak", action="store_true", help="weakest logged question type first")
    i.add_argument("--out"); i.set_defaults(fn=cmd_interview)
    s = sub.add_parser("score", help="rough STAR rubric for a written answer")
    s.add_argument("answer"); s.add_argument("--json", action="store_true")
    s.add_argument("--log", action="store_true", help="append the score to CAREERWRIGHT_HOME/practice.jsonl")
    s.add_argument("--type", help="question id from cr.py interview (e.g. conflict, tech-kafka): logged, and failure or tradeoff also checks for a look back, opener (tell me about yourself) has parts of its own")
    s.add_argument("--why", choices=["yes", "no"], help="with --type opener: does the answer say why this job? You read it; without this it is guessed from set phrases")
    s.add_argument("--app", help="application id for the log"); s.set_defaults(fn=cmd_score)
    o = sub.add_parser("offer", help="compare job offers over some years, cash and stock apart")
    o.add_argument("offers", nargs="?", help="JSON file with a list \"offers\""); o.add_argument("--years", type=int, default=4)
    o.add_argument("--example", action="store_true", help="print an offers file"); o.add_argument("--json", action="store_true")
    o.add_argument("--today", help=argparse.SUPPRESS); o.set_defaults(fn=cmd_offer)
    w = sub.add_parser("weak", help="STAR parts and question types with the lowest mean score")
    w.add_argument("--last", type=int, help="only the last N logged answers")
    w.add_argument("--json", action="store_true"); w.set_defaults(fn=cmd_weak)
    a = p.parse_args(argv)
    for f in (sys.stdout, sys.stderr):  # a name the console's code page lacks is no reason to stop
        if hasattr(f, "reconfigure"):
            f.reconfigure(errors="replace")
    a.fn(a)


if __name__ == "__main__":
    main()
