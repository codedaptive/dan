# codechi:test zit
"""Cumulative model metrics sent to the status line."""
import json
import os
import re
import subprocess
import sys
from io import StringIO
from pathlib import Path

import pytest

from dan.hooks.metrics import capture


def test_metrics_line(tmp_path, shared_files):
    project = tmp_path / "proj"
    payload = {"model": {"display_name": "Opus"}, "cost": {"total_cost_usd": 1.25},
               "context_window": {"total_input_tokens": 1500, "total_output_tokens": 500},
               "effort": {"level": "high"}, "session_id": "s", "workspace": {"current_dir": str(project)}}
    line = capture(StringIO(json.dumps(payload)), shared_files, shared_files.clock, tmp_path, "/")
    assert line == "[Opus] 2k tok  $1.25"
    assert json.loads(shared_files.read_text(tmp_path / "proj.jsonl"))["raw"] == payload


@pytest.mark.parametrize("chosen, expected", [
    pytest.param(None, ".local/state/ccdan/statusline/proj.jsonl", id="unset"),
    pytest.param("chosen", "chosen/proj.jsonl", id="set"),
])
def test_statusline_metrics_dir(tmp_path, chosen, expected):
    project = tmp_path / "proj"
    project.mkdir()
    payload = {"workspace": {"current_dir": str(project)}}
    env = {"HOME": str(tmp_path), "CLAUDE_PROJECT_DIR": str(project), "PATH": os.environ["PATH"]}
    if chosen is not None:
        env["CLAUDE_METRICS_DIR"] = str(tmp_path / chosen)
    subprocess.run(
        ["/bin/bash", str(Path(__file__).resolve().parents[3] / "bin/codeteam-statusline")],
        input=json.dumps(payload), text=True, capture_output=True, env=env, check=True,
    )
    metrics = tmp_path / expected
    assert metrics.is_file()
    (line,) = metrics.read_text().splitlines()
    assert json.loads(line)["raw"] == payload


@pytest.mark.parametrize("rows, session, expected", [
    pytest.param("mixed", "orc", 1, id="mixed-orc-key"),
    pytest.param("mixed", "Designer-Q", 2, id="mixed-designer-proxy-filer"),
    pytest.param("mixed", "Director-Q", 1, id="mixed-proxy-origin-not-owner"),
    pytest.param("mixed", "Orc-Example", 0, id="display-not-key"),
    pytest.param("mixed", "designer-q", 0, id="case-sensitive-key"),
    pytest.param("mixed", "unknown", 0, id="unknown-session"),
    pytest.param("mixed", "2026-12-05", 0, id="no-filer-not-date"),
    pytest.param("mixed", None, None, id="unset-session"),
    pytest.param("mixed", "", None, id="empty-session"),
    pytest.param("empty", "Director-Q", 0, id="empty-file"),
    pytest.param("missing", "Director-Q", None, id="missing-file"),
    pytest.param("director", "Director-Q", 3, id="director-only-director"),
    pytest.param("director", "orc", 0, id="director-only-orc"),
    pytest.param("director", "Designer-Q", 0, id="director-only-designer"),
    pytest.param("director", "Backporter-Q", 0, id="director-only-backporter"),
])
def test_statusline_personal_questions(tmp_path, rows, session, expected):
    project = tmp_path / "project"
    project.mkdir()
    questions = tmp_path / "questions.md"
    if rows == "mixed":
        questions.write_text(
            "# Open questions\n"
            "- orc-item | 2026-12-01 orc | Orc question?\n"
            "- designer-item | 2026-12-02 Designer-Q | Designer question?\n"
            "- proxy-item | 2026-12-03 Designer-Q | Filed for Director-Q?\n"
            "- director-item | 2026-12-04 Director-Q | Director question?\n"
            "- unknown-item | 2026-12-05 | Unknown filer?\n"
            "- truncated | 2026-12-06 orc \n"
        )
    elif rows == "director":
        questions.write_text(
            "- first | 2026-12-01 Director-Q | First?\n"
            "- second | 2026-12-02 Director-Q | Second?\n"
            "- third | 2026-12-03 Director-Q | Third?\n"
        )
    elif rows == "empty":
        questions.write_text("# Open questions\n")
    (tmp_path / "questions-closed.md").write_text(
        "- retired | 2026-11-01 Director-Q | Retired? | 2026-11-02 answered: yes\n"
    )
    payload = {"model": {"display_name": "Opus"}, "cost": {"total_cost_usd": 1.25},
               "context_window": {"total_input_tokens": 1500, "total_output_tokens": 500},
               "effort": {"level": "high"}, "session_id": "s", "workspace": {"current_dir": str(project)}}
    env = {"HOME": str(tmp_path), "CLAUDE_PROJECT_DIR": str(project), "PATH": os.environ["PATH"]}
    if session is not None:
        env["CODETEAM_SESSION"] = session
    result = subprocess.run(
        ["/bin/bash", str(Path(__file__).resolve().parents[3] / "bin/codeteam-statusline"), str(questions)],
        input=json.dumps(payload), text=True, capture_output=True, env=env, cwd=project, check=True,
    )
    assert "[Opus] 2k tok  $1.25" in result.stdout
    assert "Effort: high" in result.stdout
    counts = re.findall(r"\bMy questions: (\d+)\b", result.stdout)
    assert counts == ([] if expected is None else [str(expected)])
    metrics = tmp_path / ".local/state/ccdan/statusline/project.jsonl"
    assert json.loads(metrics.read_text().splitlines()[0])["raw"] == payload


def test_question_list_team_overview(tmp_path):
    root = Path(__file__).resolve().parents[3]
    team = tmp_path / "team"
    team.mkdir()
    rows = [
        "- one | 2026-12-01 orc | First?",
        "- two | 2026-12-02 Designer-Q | Filed for Director-Q?",
        "- unknown | 2026-12-03 | Unknown filer?",
    ]
    (team / "questions.md").write_text("# Open questions\n" + "\n".join(rows) + "\n")
    (team / "questions-closed.md").write_text("- retired | 2026-11-01 orc | Retired?\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(tmp_path))}\n")
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"], "PYTHONPATH": str(root / "lib"),
           "CODETEAM_SESSION": "Director-Q"}
    result = subprocess.run([sys.executable, str(root / "bin/codeteam-question"), str(manifest), "list"],
                            text=True, capture_output=True, env=env, cwd=tmp_path, check=True)
    assert result.stdout.splitlines() == [*rows, "3 open questions for the user"]
