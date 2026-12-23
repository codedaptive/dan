# codechi:test rit
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def setup_question(tmp_path: Path, session: str, manifest_extra: str, backend: str,
                   questions: str) -> tuple[list[str], dict[str, str]]:
    root = Path(__file__).resolve().parents[3]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'product = "sample"\nworktree_root = "{tmp_path}"\n' + manifest_extra)
    if backend:
        ledger = tmp_path / "team/ledger"
        ledger.mkdir(parents=True)
        (ledger / "memory-backend").write_text(backend)
    if questions:
        team = tmp_path / "team"
        team.mkdir(exist_ok=True)
        (team / "questions.md").write_text(questions)
    env = os.environ | {
        "CODETEAM_SESSION": session,
        "HOME": str(tmp_path),
        "PYTHONPATH": os.pathsep.join((str(root / "lib"), os.environ.get("PYTHONPATH", ""))),
    }
    return [sys.executable, str(root / "bin/codeteam-question"), str(manifest)], env


@pytest.mark.parametrize("session,manifest_extra,backend,questions,steps", [
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
    ], id="writer-orc"),
    pytest.param("Orchestrator", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
    ], id="writer-default-orchestrator"),
    pytest.param("Conductor", '[seats]\norchestrator = "Conductor"\n', "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
    ], id="writer-seats-orchestrator"),
    pytest.param("Orchestrator", '[seats]\norchestrator = "Conductor"\n', "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "",
         "Orchestrator does not keep the questions file; send the question to the orchestrator", ""),
    ], id="writer-default-refused-when-set"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
        (["answered", "q1", "fine"], 0,
         "q1: answered; the status bar now shows 0", "", " answered by codeteam: fine"),
        (["ask", "--id", "q1", "--problem", "Again."], 2, "", "q1 is already used", ""),
    ], id="closed-id"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
        (["ask", "--id", "q1", "--problem", "Again."], 2, "", "q1 is already used", ""),
    ], id="open-id"),
    pytest.param("", "", "", "", [
        (["ask", "--id", "q3", "--problem", "We keep x."], 0,
         "q3: asked; the status bar now shows 1", "", ""),
        (["answered", "q3", "take  b"], 0,
         "q3: answered; the status bar now shows 0", "", " answered by Bob: take b"),
    ], id="default-closer"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q2", "--problem", "Ship it?", "--option", "x", "--option", "y",
          "--pick", "yes", "--detail", "r.md"], 0,
         "q2: asked; the status bar now shows 1", "", ""),
        (["withdraw", "q2", "--reason", "moot  now"], 0,
         "q2: withdraw; the status bar now shows 0", "", " withdrawn by codeteam: moot now"),
    ], id="withdraw"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q 1", "--problem", "We keep x."], 2, "",
         "codeteam-question: the id is letters, digits, '.', '_' and '-' only", ""),
    ], id="invalid-id"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q1", "--problem", "Ship it?", "--option", "x"], 2, "",
         "codeteam-question: a question gives at least two options (--option twice or more)", ""),
    ], id="one-option"),
    pytest.param("codeteam", "", "", "", [
        (["answered", "qX", "fine"], 2, "", "no open question qX", ""),
    ], id="not-open"),
    pytest.param("codeteam", "", "garbage\n", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "", "invalid memory backend", ""),
    ], id="invalid-backend-record"),
    pytest.param("codeteam", '[memory]\nbackend = "nope"\n', "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "", "nope", ""),
    ], id="invalid-backend-manifest"),
    pytest.param("codeteam", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         "q1: asked; the status bar now shows 1", "", ""),
        (["list"], 0, "1 open question for the user", "", ""),
    ], id="list"),
    pytest.param("reader", "", "", "", [
        (["check"], 0, "0 in form, 0 not", "", ""),
    ], id="check-empty"),
    pytest.param("reader", "", "", "- q1 | 2026-12-01 Bob | Ok?\n- stray\n", [
        (["check"], 1, "not a question in form: - stray\n1 in form, 1 not", "", ""),
    ], id="check-stray"),
])
def test_question_bin(tmp_path, setup_question, steps) -> None:
    command, env = setup_question
    for args, code, stdout, stderr, closed in steps:
        result = subprocess.run(command + args, env=env, capture_output=True, text=True)
        assert result.returncode == code, result.stderr
        if stdout:
            assert all(line in result.stdout.splitlines() for line in stdout.splitlines())
        else:
            assert result.stdout == ""
        if stderr:
            assert stderr in result.stderr
        else:
            assert result.stderr == ""
        assert "Traceback" not in result.stderr
        if closed:
            lines = (tmp_path / "team/questions-closed.md").read_text().splitlines()
            assert len(lines) == 1 and lines[0].startswith(f"- {args[1]} | ") and lines[0].endswith(closed)
            if args[0] == "withdraw":
                assert " | Options: (a) x; (b) y | Recommend: yes | Detail: r.md | " in lines[0]
        if args == ["list"]:
            assert re.search(r"(?m)^- q1 \| \d{4}-\d{2}-\d{2} codeteam \| We keep x\.$", result.stdout)
