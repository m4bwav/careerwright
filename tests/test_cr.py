import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CR = ROOT / "scripts" / "cr.py"
FX = Path(__file__).parent / "fixtures"


def run(*args, env=None):
    return subprocess.run([sys.executable, str(CR), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=env)


def make_docx(path, body):
    xml = f'<?xml version="1.0"?><w:document xmlns:w="w"><w:body>{body}</w:body></w:document>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def para(t):
    return f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>"


def test_keywords_finds_missing_terms():
    r = run("keywords", FX / "posting.txt", FX / "resume.md", "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    missing = {t["term"] for t in d["terms"] if not t["in_resume"]}
    present = {t["term"] for t in d["terms"] if t["in_resume"]}
    assert {"kafka", "kubernetes"} <= missing
    assert {"c#", ".net", "postgresql"} <= present
    assert 0 < d["coverage"] < 100


def test_lint_clean_markdown():
    r = run("lint", FX / "resume.md")
    assert r.returncode == 0, r.stdout
    assert "error" not in r.stdout


def test_lint_flags_table_and_columns_in_docx(tmp_path):
    p = tmp_path / "r.docx"
    body = para("Alex Example") + para("alex@example.com") + "<w:tbl><w:tr><w:tc>" + para("Skills") + "</w:tc></w:tr></w:tbl>"
    body += '<w:sectPr><w:cols w:space="720" w:num="2"/></w:sectPr>'
    make_docx(p, body)
    r = run("lint", p, "--json")
    assert r.returncode == 1
    msgs = " ".join(i["msg"] for i in json.loads(r.stdout))
    assert "table" in msgs and "2-column" in msgs and "experience" in msgs


def test_lint_flags_missing_email(tmp_path):
    p = tmp_path / "r.md"
    p.write_text((FX / "resume.md").read_text(encoding="utf-8").replace("alex@example.com", "alex at example"), encoding="utf-8")
    r = run("lint", p)
    assert r.returncode == 1 and "no email" in r.stdout


def test_render_json_resume(tmp_path):
    out = tmp_path / "r.md"
    r = run("render", FX / "resume.json", "--out", out)
    assert r.returncode == 0, r.stderr
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# Alex Example")
    assert "## Experience" in md and "2019-03 to Present" in md and "|" in md.splitlines()[2]
    assert "BS Computer Science, State University 2011-09 to 2015-05" in md


def test_render_rejects_non_resume(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{}", encoding="utf-8")
    assert run("render", p).returncode == 2


def test_tracker_flow(tmp_path):
    f = tmp_path / "apps.json"
    assert run("track", "add", "--company", "Acme", "--title", "Engineer", "--link", "https://e/1", "--file", f, "--today", "2026-01-01").returncode == 0
    assert run("track", "add", "--company", "Acme", "--title", "Engineer", "--link", "https://e/1", "--file", f).returncode == 2
    r = run("track", "move", "1", "--stage", "applied", "--note", "sent", "--file", f, "--today", "2026-01-02")
    assert "follow up 2026-01-09" in r.stdout
    assert "nothing due" in run("track", "due", "--file", f, "--today", "2026-01-05").stdout
    assert "2 day(s) late" in run("track", "due", "--file", f, "--today", "2026-01-11").stdout
    run("track", "move", "1", "--stage", "rejected", "--file", f, "--today", "2026-01-12")
    assert "#1" not in run("track", "list", "--file", f).stdout
    assert "#1" in run("track", "list", "--all", "--file", f).stdout
    d = json.loads(f.read_text(encoding="utf-8"))
    assert [h["stage"] for h in d["applications"][0]["history"]] == ["wishlist", "applied", "rejected"]


def test_import_leads_skips_rejected_and_duplicates(tmp_path):
    f = tmp_path / "apps.json"
    r = run("track", "import-leads", FX / "leads.md", "--file", f)
    assert "imported 2" in r.stdout
    assert "imported 0" in run("track", "import-leads", FX / "leads.md", "--file", f).stdout
    d = json.loads(f.read_text(encoding="utf-8"))
    assert {a["company"] for a in d["applications"]} == {"Acme Corp", "Initech"}
    assert d["applications"][0]["link"] == "https://example.com/jobs/1"


def test_stale_wishlist(tmp_path):
    f = tmp_path / "apps.json"
    run("track", "add", "--company", "A", "--title", "T", "--file", f, "--today", "2026-01-01")
    assert "stale wishlist #1" in run("track", "due", "--file", f, "--today", "2026-01-20").stdout


def test_interview_questions_are_askwright_text(tmp_path):
    out = tmp_path / "q.json"
    r = run("interview", "--role", "Backend Engineer", "--posting", FX / "posting.txt", "--count", "3", "--out", out)
    assert r.returncode == 0, r.stderr
    qs = json.loads(out.read_text(encoding="utf-8"))["questions"]
    assert len(qs) >= 4
    for q in qs:
        assert q["kind"] == "text" and q["question"].endswith("?") and q["background"] and q["why"]
        assert q["guess"]["confidence"] == "low" and len(q["title"]) <= 80
    assert len({q["id"] for q in qs}) == len(qs)


def test_score_star():
    r = run("score", FX / "answer.txt", "--json")
    d = json.loads(r.stdout)
    assert d["score"] == 4, d


def test_score_weak_answer(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("We worked hard and we shipped it.", encoding="utf-8")
    d = json.loads(run("score", p, "--json").stdout)
    assert d["score"] < 3 and any("short" in n for n in d["notes"])


NO_LOOKBACK = ("Last year our data migration failed halfway. I was asked to bring the old system back. I found the bad "
               "batch, I wrote a rollback script and I ran it on a copy first. We were back online in 4 hours.")


def test_score_notes_missing_look_back_only_where_asked(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text(NO_LOOKBACK, encoding="utf-8")
    plain = json.loads(run("score", p, "--json").stdout)
    failure = json.loads(run("score", p, "--type", "failure", "--json").stdout)
    conflict = json.loads(run("score", p, "--type", "conflict", "--json").stdout)
    assert failure["score"] == plain["score"] == conflict["score"]
    assert failure["reflection"] is False
    assert any("look back" in n for n in failure["notes"])
    assert not any("look back" in n for n in plain["notes"] + conflict["notes"])
    p.write_text(NO_LOOKBACK + " Since then every migration gets a dry run on a full copy.", encoding="utf-8")
    d = json.loads(run("score", p, "--type", "tradeoff", "--json").stdout)
    assert d["reflection"] is True and not any("look back" in n for n in d["notes"])
    # A look-back word in the middle of the story is not a look back.
    p.write_text("I learned from the logs that the batch was bad. " + NO_LOOKBACK, encoding="utf-8")
    d = json.loads(run("score", p, "--type", "failure", "--json").stdout)
    assert d["reflection"] is False
    p.write_text("", encoding="utf-8")
    r = run("score", p, "--type", "failure")
    assert r.returncode == 0 and "look back" in r.stdout


def test_score_notes_a_late_start(tmp_path):
    p = tmp_path / "a.txt"
    before = ("In 2024 our store had an old booking system that three teams used every day. It ran on two servers in the back room, "
              "and nobody knew who owned it. The vendor was gone, the manual was lost, and each spring the sales week made it slower. "
              "I was the newest engineer and I worked in the web team. It was my job to get a report out by Friday and the system was down again. ")
    p.write_text(before + "I fixed it and I changed the job. The result was 3 hours less downtime.", encoding="utf-8")
    d = json.loads(run("score", p, "--json").stdout)
    assert d["score"] == 4 and any(n.startswith("late start") for n in d["notes"])
    p.write_text("Our booking system was down on 3 Fridays. I read the logs. " + before.replace("I was", "I stayed"), encoding="utf-8")
    assert "late start" not in run("score", p).stdout
    p.write_text("It was a hard year. " * 20, encoding="utf-8")
    assert "late start" in run("score", p).stdout
    p.write_text("It was a hard year.", encoding="utf-8")
    assert "late start" not in run("score", p).stdout


def test_score_knows_actions_and_results_in_other_words(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("Our import failed twice a week. I read the logs and I called the supplier. We agreed on one format. It has failed once in 9 months.", encoding="utf-8")
    parts = json.loads(run("score", p, "--json").stdout)["parts"]
    assert parts["action"] and parts["result"]
    p.write_text("In 2023 we had 4 teams, which was a lot. I was new and I worked at the bank. I felt lost. It went on. Nobody helped. That was that.", encoding="utf-8")
    parts = json.loads(run("score", p, "--json").stdout)["parts"]
    assert not parts["action"] and not parts["result"]
    story = "Our import failed twice a week. i read the logs, then i called the supplier. "
    for end, result in (("I ran 12 tests on 3 servers.", False), ("I cut the time by 40%.", True), ("The import takes 4 minutes now.", True),
                        ("It has failed once in 9 months. Two teams took the format over. The lesson was to ask early. I learned that a call beats a ticket.", True),
                        ("Everybody was glad.", False)):
        p.write_text(story + end, encoding="utf-8")
        parts = json.loads(run("score", p, "--json").stdout)["parts"]
        assert parts["action"] and parts["result"] is result, end


def test_a_closed_entry_with_a_date_is_due(tmp_path):
    f = tmp_path / "t.json"
    run("track", "add", "--file", f, "--company", "Example Co", "--title", "Dev", "--stage", "applied", "--today", "2026-12-30")
    r = run("track", "move", "1", "--file", f, "--stage", "rejected", "--follow-up", "2027-02-30", "--today", "2026-12-30")
    assert r.returncode == 2 and "no date" in r.stderr
    run("track", "move", "1", "--file", f, "--stage", "rejected", "--follow-up", "2027-06-30", "--today", "2026-12-30")
    assert "nothing due" in run("track", "due", "--file", f, "--today", "2027-06-29").stdout
    assert "try again #1 Example Co: Dev (rejected), 2027-06-30" in run("track", "due", "--file", f, "--today", "2027-06-30").stdout
    assert "try again #1" in run("track", "due", "--file", f, "--days", "400", "--today", "2026-12-30").stdout
    run("track", "move", "1", "--file", f, "--stage", "rejected", "--today", "2027-07-01")
    assert "nothing due" in run("track", "due", "--file", f, "--days", "400", "--today", "2027-07-01").stdout


def test_a_date_of_the_persons_own_when_adding_and_a_bad_one_in_the_file(tmp_path):
    f = tmp_path / "t.json"
    run("track", "add", "--file", f, "--company", "A", "--title", "Dev", "--stage", "offer", "--follow-up", "2027-01-20", "--today", "2027-01-01")
    run("track", "add", "--file", f, "--company", "B", "--title", "Dev", "--stage", "applied", "--today", "2027-01-01")
    assert "follow up #1" not in run("track", "due", "--file", f, "--today", "2027-01-19").stdout
    assert "follow up #1" in run("track", "due", "--file", f, "--today", "2027-01-20").stdout
    d = json.loads(f.read_text(encoding="utf-8"))
    d["applications"][0]["follow_up"] = "next week"
    f.write_text(json.dumps(d), encoding="utf-8")
    r = run("track", "due", "--file", f, "--today", "2027-01-20")
    assert r.returncode == 0 and "follow up #2" in r.stdout and "#1 A: follow_up is no date: next week" in r.stderr
    assert json.loads(f.read_text(encoding="utf-8")) == d


def offers(tmp_path, *rows, args=()):
    p = tmp_path / "offers.json"
    p.write_text(json.dumps({"offers": list(rows)}), encoding="utf-8")
    return run("offer", p, *args)


BACK = {"company": "Back", "salary": 160000, "bonus": 0, "signing": [60000, 45000], "repay": "pro rata", "match": 3200, "health": 1800,
        "stock": {"kind": "shares", "value": 220000, "vest": [5, 15, 40, 40]}, "written": True, "decide_by": "2027-02-10"}
FRONT = {"company": "Front", "salary": 172000, "bonus": "15%", "match": 8600, "health": 1200,
         "stock": {"kind": "shares", "value": 180000, "vest": [38, 32, 20, 10]}, "written": True, "decide_by": "2027-02-20"}


def test_offers_on_one_scale(tmp_path):
    d = json.loads(offers(tmp_path, BACK, FRONT, args=("--json",)).stdout)
    back, front = d["offers"]
    assert back["mean"] == {"cash": 161400 + 105000 / 4, "bonus": 0, "stock": 55000}
    assert front["mean"] == {"cash": 179400, "bonus": 25800, "stock": 45000}
    assert [y["stock"] for y in back["years"]] == [11000, 33000, 88000, 88000] and back["years"][1]["cash"] == 206400
    assert d["by_all"] == ["Front", "Back"] and d["by_cash"] == ["Back", "Front"] and back["ask"] == front["ask"] == []
    # 7,550 a year is what Back lacks; it pays no bonus on salary. The other way round 15% of a raise comes on top.
    assert any("Back would need 7,550 more salary" in n for n in d["notes"])
    d = json.loads(offers(tmp_path, {**BACK, "salary": 190000}, FRONT, args=("--json",)).stdout)
    assert any("Front would need 19,522 more salary" in n for n in d["notes"])
    d = json.loads(offers(tmp_path, BACK, FRONT, args=("--json", "--years", "2")).stdout)
    assert d["offers"][0]["mean"]["stock"] == 22000


def test_an_offer_that_leads_by_its_stock_alone(tmp_path):
    startup = {"company": "Startup", "salary": 185000, "bonus": 0, "stock": {"kind": "options", "value": 400000, "vest": [25] * 4}}
    out = offers(tmp_path, startup, FRONT).stdout
    # 205,200 against 185,000 without stock; 100,000 against 45,000 of stock a year: level at 20,200 / 55,000
    assert "Startup is ahead of Front only through its stock, and only while stock is worth more than 37%" in out
    assert "strike price" in out and "the offer in writing" in out and "the date you have to decide by" in out
    assert "first deadline: Front, 2027-02-20" in out
    assert "only through" not in offers(tmp_path, FRONT, {**startup, "stock": None}).stdout


def test_what_an_offer_leaves_out_is_asked(tmp_path):
    out = offers(tmp_path, {"company": "Thin", "salary": 100000, "signing": 5000, "stock": {"value": 40000}}).stdout
    for word in ("yearly bonus", "paid back when you leave", "retirement plan", "health insurance", "vesting schedule", "shares or options", "in writing", "decide by"):
        assert word in out, word
    assert "new grants after year 4" in offers(tmp_path, BACK, args=("--years", "5")).stdout


def test_offers_over_a_short_stay_past_deadlines_and_names_from_abroad(tmp_path):
    out = offers(tmp_path, BACK, args=("--years", "1", "--today", "2027-02-11")).stdout
    # 160,000 + 60,000 + 3,200 - 1,800; the second part of the signing bonus falls due after the year
    assert "221,400" in out and "45,000 of the signing bonus comes after year 1 and is left out" in out
    assert "the deadline 2027-02-10 has passed" in out
    assert "first deadline: Front" in offers(tmp_path, BACK, FRONT, args=("--today", "2027-02-11")).stdout
    out = offers(tmp_path, {**BACK, "stock": {"value": 1000, "kind": "RSU"}}).stdout
    assert "shares or options" not in out
    r = offers(tmp_path, {**BACK, "company": "\u682a\u5f0f Za\u017c"})
    assert r.returncode == 0 and "Traceback" not in r.stderr


def test_offers_that_cannot_be_read(tmp_path):
    for bad, word in (({"company": "X"}, "yearly salary"), ({"salary": 1}, "company name"), ({**BACK, "salary": "160k"}, "a number of 0 or more"),
                      ({**BACK, "salary": -1}, "a number of 0 or more"), ({**BACK, "salary": 10 ** 400}, "a number of 0 or more"), ({**BACK, "salary": float("nan")}, "a number of 0 or more"),
                      ({**BACK, "bonus": "ten percent"}, "share of the salary"), ({**BACK, "wage": 3}, "unknown wage"), ({**BACK, "stock": {"value": 1, "vest": [50, 25]}}, "add up to 75%"),
                      ({**BACK, "stock": {"value": 1, "vest": []}}, "percent for each year"), ({**BACK, "stock": 5}, "an object with value"), ({**BACK, "decide_by": "Friday"}, "is no date"),
                      ({**BACK, "written": "no"}, "true or false"), ("Back", "company name")):
        r = offers(tmp_path, bad)
        assert r.returncode == 2 and word in r.stderr and "Traceback" not in r.stderr, (bad, r.stderr)
    assert "different currencies" in offers(tmp_path, {**BACK, "currency": "EUR"}, {**FRONT, "currency": "USD"}).stderr
    assert "give it for each" in offers(tmp_path, {**BACK, "currency": "EUR"}, FRONT).stderr
    assert offers(tmp_path, {**BACK, "currency": "usd "}, {**FRONT, "currency": "USD"}).returncode == 0
    for bad, word in (({**BACK, "currency": ["USD"]}, "a code"), ({**BACK, "salary": 62}, "no yearly amount"), ({**BACK, "bonus": 10}, '"10%"'), ({**BACK, "bonus": 0.15}, '"15%"')):
        r = offers(tmp_path, bad)
        assert r.returncode == 2 and word in r.stderr, (bad, r.stderr)
    assert "--years" in offers(tmp_path, BACK, args=("--years", "0")).stderr
    p = tmp_path / "x.json"
    for raw in ("", "[]", "{}", "3"):
        p.write_text(raw, encoding="utf-8")
        assert run("offer", p).returncode == 2
    assert run("offer").returncode == 2 and run("offer", tmp_path / "none.json").returncode == 2
    p.write_text(run("offer", "--example").stdout, encoding="utf-8")
    assert run("offer", p).returncode == 0


def test_look_back_accepts_curly_apostrophes_and_taught(tmp_path):
    p = tmp_path / "a.txt"
    for close in ("I\u2019d split the batch.", "We\u2019d split the batch.", "I'd split the batch.", "We'd split the batch.",
                  "It taught me to split the batch.", "It taught us to split the batch."):
        p.write_text(NO_LOOKBACK + " " + close, encoding="utf-8")
        d = json.loads(run("score", p, "--type", "failure", "--json").stdout)
        assert d["reflection"] is True and not any("look back" in n for n in d["notes"]), close


NO_RESULT = "When we were short on testers, I needed to fix the flaky build. I wrote a retry script, I fixed the cache and I added a check."


def _env(home):
    import os
    return {**os.environ, "CAREERWRIGHT_HOME": str(home)}


def test_weak_ranks_logged_result_first(tmp_path):
    env = _env(tmp_path / "home")
    weak = tmp_path / "weak.txt"
    weak.write_text(NO_RESULT, encoding="utf-8")
    for ans, typ in [(FX / "answer.txt", "conflict"), (FX / "answer.txt", "conflict"), (weak, "pressure")]:
        r = run("score", ans, "--log", "--type", typ, "--app", "1", env=env)
        assert r.returncode == 0, r.stderr
    lines = (tmp_path / "home" / "practice.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    row = json.loads(lines[2])
    assert set(row) == {"date", "app_id", "question_type", "star_part_scores", "total"}
    assert row["star_part_scores"]["result"] == 0
    d = json.loads(run("weak", "--json", env=env).stdout)
    assert d["star_parts"][0]["part"] == "result"
    assert d["question_types"][0]["type"] == "pressure"
    assert json.loads(run("weak", "--last", "2", "--json", env=env).stdout)["answers"] == 2
    out = tmp_path / "q.json"
    r = run("interview", "--count", "3", "--tech", "0", "--focus-weak", "--out", out, env=env)
    assert r.returncode == 0, r.stderr
    qs = json.loads(out.read_text(encoding="utf-8"))["questions"]
    assert qs[0]["id"] == "pressure" and len(qs) == 3
    r = run("interview", "--count", "3", "--tech", "0", "--out", out, env=env)
    qs = json.loads(out.read_text(encoding="utf-8"))["questions"]
    assert [q["id"] for q in qs] == ["opener", "conflict", "failure", "ownership"]


def test_weak_with_no_log(tmp_path):
    r = run("weak", env=_env(tmp_path / "empty"))
    assert r.returncode == 0
    assert "no practice logged" in r.stdout


def test_weak_skips_bad_rows_and_validates(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    good = {"date": "2026-12-01", "app_id": None, "question_type": "conflict",
            "star_part_scores": {"situation": 1, "task": 1, "action": 1, "result": 0}, "total": 3}
    (home / "practice.jsonl").write_text("[1,2]\n" + '{"total":"abc"}\n' + json.dumps(good) + "\n", encoding="utf-8")
    env = _env(home)
    r = run("weak", "--json", env=env)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["answers"] == 1
    r = run("interview", "--count", "2", "--tech", "0", "--focus-weak", env=env)
    assert r.returncode == 0, r.stderr
    r = run("weak", "--last", "0", env=env)
    assert r.returncode == 2 and "--last" in r.stderr
    (home / "practice.jsonl").write_text(json.dumps({**good, "question_type": "nope"}) + "\n", encoding="utf-8")
    r = run("interview", "--count", "2", "--tech", "0", "--focus-weak", env=env)
    assert r.returncode == 0 and "no logged question type" in r.stderr
    r = run("score", FX / "answer.txt", "--log", "--type", "nope", env=env)
    assert r.returncode == 0 and "not a known question id" in r.stderr


def test_a_log_that_was_cut_or_edited(tmp_path):
    env, log = _env(tmp_path / "home"), tmp_path / "home" / "practice.jsonl"
    score = ("score", FX / "answer.txt", "--log", "--type", "conflict")
    run(*score, env=env); run(*score, env=env)
    good = log.read_bytes()
    for raw, unread, answers in ((good.rstrip(), 0, 3), (b"\xef\xbb\xbf" + good, 0, 3), (good[:-20], 1, 2)):
        log.write_bytes(raw)
        r = run(*score, env=env)
        assert r.returncode == 0, r.stderr
        assert log.read_bytes().startswith(raw)
        r = run("weak", "--json", env=env)
        assert json.loads(r.stdout)["answers"] == answers
        assert ("1 line(s)" in r.stderr) == bool(unread)
    raw = good.decode().encode("utf-16")
    log.write_bytes(raw)
    for call in (score, ("weak",)):
        r = run(*call, env=env)
        assert r.returncode == 2 and "not UTF-8" in r.stderr and "Traceback" not in r.stderr
    assert log.read_bytes() == raw


def test_a_damaged_tracker_is_named_and_kept(tmp_path):
    f = tmp_path / "t.json"
    add = ("track", "add", "--company", "Acme", "--title", "Dev", "--file", f)
    assert run(*add).returncode == 0
    good = f.read_bytes()
    for raw in (good[:-9], b"[]", good.decode().encode("utf-16")):
        f.write_bytes(raw)
        r = run(*add)
        assert r.returncode == 2 and "t.json" in r.stderr and "Traceback" not in r.stderr
        assert f.read_bytes() == raw
    f.write_bytes(b"\xef\xbb\xbf" + good)
    assert run(*add).returncode == 0


def test_a_file_that_is_no_tracker(tmp_path):
    env, f = _env(tmp_path / "home"), tmp_path / "home" / "applications.json"
    f.parent.mkdir(exist_ok=True)
    for raw in ("[]", "null", "{}", '{"applications": 5}', '{"applications": [5]}'):
        f.write_text(raw, encoding="utf-8")
        for call in (("track", "list"), ("track", "add", "--company", "A", "--title", "B")):
            r = run(*call, env=env)
            assert r.returncode == 2 and "not a tracker file" in r.stderr, (raw, r.stderr)
        assert f.read_text(encoding="utf-8") == raw


OPENER_GOOD = ("I'm a backend developer at a parcel firm. Before that I spent four years at a bank, where I rebuilt the "
               "payment queue and cut failed transfers by 30%. I like work where a fault costs somebody money. I'm now "
               "looking for a role with more say in the design, and your team owns its services from end to end.")


def _opener(tmp_path, text, *extra, env=None):
    p = tmp_path / "o.txt"
    p.write_text(text, encoding="utf-8")
    r = run("score", p, "--type", "opener", "--json", *extra, env=env)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_opener_is_read_by_its_own_parts(tmp_path):
    d = _opener(tmp_path, OPENER_GOOD)
    assert d["score"] == 4 and set(d["parts"]) == {"now", "before", "number", "why this job"}
    assert not any("missing" in n for n in d["notes"])
    no_end = OPENER_GOOD[: OPENER_GOOD.index(" I'm now looking")]
    d = _opener(tmp_path, no_end)
    assert not d["parts"]["why this job"] and any("no set phrase for it" in n for n in d["notes"])
    d = _opener(tmp_path, "I have 12 years of experience and I graduated in 2014.")
    assert not d["parts"]["number"] and d["parts"]["before"]
    assert _opener(tmp_path, "The weather is fine today.")["score"] == 0
    assert _opener(tmp_path, "")["score"] == 0


@pytest.mark.parametrize("end, there", [
    ("That is why this senior role stood out to me.", True), ("I want to lead a team again.", True),
    ("What pulls me toward Alder is the scale.", True), ("I think I am a good fit.", True),
    ("My next role at Birch was harder.", False), ("During this internship I worked with Kafka.", False),
    ("I worked on the appeal module and the job of sorting parcels.", False), ("I am always eager to learn and grow.", False),
])
def test_opener_end_says_why_this_job(tmp_path, end, there):
    assert _opener(tmp_path, "I'm a tester. I wrote 40 checks. " + end)["parts"]["why this job"] is there


def test_opener_shows_what_the_guess_goes_by_and_the_reader_decides(tmp_path):
    own_words = "I do the books for three practices. Before that I was at a tax firm and handled 200 returns. That's why I applied."
    d = _opener(tmp_path, own_words)
    assert d["parts"] == {"now": True, "before": True, "number": True, "why this job": False}
    assert any("That's why I applied." in n and "--why yes" in n for n in d["notes"]) and not any("does not say why" in n for n in d["notes"])
    d = _opener(tmp_path, own_words, "--why", "yes")
    assert d["score"] == 4 and not any("why" in n for n in d["notes"])
    no_reason = "I'm a carpenter. I built 31 kitchens. One customer said my team was the perfect fit for her house. I kept it."
    d = _opener(tmp_path, no_reason)
    assert d["parts"]["why this job"] and any("perfect fit for her house" in n and "--why no" in n for n in d["notes"])
    d = _opener(tmp_path, no_reason, "--why", "no")
    assert not d["parts"]["why this job"] and any("does not say why you want this job" in n for n in d["notes"])


def test_why_is_for_the_opener_only(tmp_path):
    r = run("score", FX / "answer.txt", "--type", "conflict", "--why", "yes", env=_env(tmp_path))
    assert r.returncode == 2 and "--type opener" in r.stderr


@pytest.mark.parametrize("text, now, before", [
    ("I drive a truck. Before that I was in the army.", True, True), ("I do the accounts. Before that I ran a shop.", True, True), ("I did two years of college.", False, True),
    ("I was born in Leeds.", False, False), ("I mostly look after the night desk.", True, True),
])
def test_opener_sees_other_trades(tmp_path, text, now, before):
    p = _opener(tmp_path, text)["parts"]
    assert (p["now"], p["before"]) == (now, before)


def test_opener_length_notes(tmp_path):
    assert any("short" in n for n in _opener(tmp_path, "I'm a tester.")["notes"])
    assert any("long" in n for n in _opener(tmp_path, "I wrote a test. " * 80)["notes"])


def test_opener_log_stays_out_of_the_star_means(tmp_path):
    env = _env(tmp_path / "home")
    _opener(tmp_path, "I'm a tester.", "--log", env=env)
    run("score", FX / "answer.txt", "--type", "conflict", "--log", env=env)
    d = json.loads(run("weak", "--json", env=env).stdout)
    assert {p["part"] for p in d["star_parts"]} == {"situation", "task", "action", "result"} and all(p["n"] == 1 for p in d["star_parts"])
    assert d["question_types"][0] == {"type": "opener", "mean": 1.0, "n": 1}
    out = tmp_path / "q.json"
    run("interview", "--count", "3", "--tech", "0", "--focus-weak", "--out", out, env=env)
    qs = json.loads(out.read_text(encoding="utf-8"))["questions"]
    assert [q["id"] for q in qs] == ["opener", "conflict", "failure"]
    assert "STAR shape: " not in qs[0]["background"] and "STAR shape: " in qs[1]["background"]


def test_count_zero_asks_only_about_the_tools(tmp_path):
    out = tmp_path / "q.json"
    run("interview", "--posting", FX / "posting.txt", "--count", "0", "--out", out)
    assert all(q["id"].startswith("tech-") for q in json.loads(out.read_text(encoding="utf-8"))["questions"])
