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
