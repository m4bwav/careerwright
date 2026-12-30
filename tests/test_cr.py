import json
import subprocess
import sys
import zipfile
from pathlib import Path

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
    assert json.loads(out.read_text(encoding="utf-8"))["questions"][0]["id"] == "conflict"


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
