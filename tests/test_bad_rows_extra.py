# Provenance: harvest alla-career-memory, idea from https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_apps_with_memory_tutorials/adk_career_coach_agent_memory (Apache-2.0); tests written fresh.
import json, os, subprocess, sys
from pathlib import Path

CR = Path(__file__).resolve().parents[1] / "scripts" / "cr.py"


def test_weak_skips_unhashable_type_and_nan(tmp_path):
    rows = [{"question_type": ["x"], "total": 1, "star_part_scores": {"result": 0}},
            {"question_type": "conflict", "total": "nan", "star_part_scores": {}},
            {"question_type": "failure", "total": 1, "star_part_scores": {"result": "inf"}},
            {"question_type": "failure", "total": 2, "star_part_scores": {"result": 0.5}}]
    (tmp_path / "practice.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    env = dict(os.environ, CAREERWRIGHT_HOME=str(tmp_path))
    out = subprocess.run([sys.executable, str(CR), "weak"], env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "nan" not in out.stdout and "conflict" not in out.stdout and "failure" in out.stdout


def test_weak_rejects_out_of_range_and_focus_respects_count_zero(tmp_path):
    rows = [{"question_type": "a", "total": 1e308, "star_part_scores": {}},
            {"question_type": "b", "total": 2, "star_part_scores": {"result": 5}},
            {"question_type": "conflict", "total": 1, "star_part_scores": {}}]
    (tmp_path / "practice.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    env = dict(os.environ, CAREERWRIGHT_HOME=str(tmp_path))
    out = subprocess.run([sys.executable, str(CR), "weak"], env=env, capture_output=True, text=True)
    assert out.returncode == 0 and "inf" not in out.stdout and "a:" not in out.stdout and "b:" not in out.stdout
    out = subprocess.run([sys.executable, str(CR), "interview", "--count", "0", "--tech", "0", "--focus-weak"],
                         env=env, capture_output=True, text=True)
    assert out.returncode == 0 and "conflict" not in out.stdout.lower()


def test_weak_skips_huge_int_and_bool(tmp_path):
    lines = ['{"question_type": "a", "total": ' + "9" * 400 + ', "star_part_scores": {}}',
             '{"question_type": "b", "total": 1, "star_part_scores": {"result": ' + "9" * 400 + '}}',
             '{"question_type": "c", "total": true, "star_part_scores": {}}',
             '{"question_type": "failure", "total": 2, "star_part_scores": {}}']
    (tmp_path / "practice.jsonl").write_text("\n".join(lines), encoding="utf-8")
    env = dict(os.environ, CAREERWRIGHT_HOME=str(tmp_path))
    out = subprocess.run([sys.executable, str(CR), "weak"], env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "failure" in out.stdout and "a:" not in out.stdout and "b:" not in out.stdout and "c:" not in out.stdout


def test_weak_json_empty_log_is_json(tmp_path):
    env = dict(os.environ, CAREERWRIGHT_HOME=str(tmp_path))
    out = subprocess.run([sys.executable, str(CR), "weak", "--json"], env=env, capture_output=True, text=True)
    assert out.returncode == 0 and json.loads(out.stdout)["answers"] == 0
