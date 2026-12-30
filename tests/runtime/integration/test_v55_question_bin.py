# codechi:test rit
import re
import subprocess

import pytest


@pytest.mark.parametrize("session,manifest_extra,backend,questions,steps", [
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         1, "", ""),
    ], id="writer-orc"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         1, "", ""),
        (["answered", "q1", "fine"], 0,
         0, "", " answered by orc: fine"),
        (["ask", "--id", "q1", "--problem", "Again."], 2, "", "q1 is already used", ""),
    ], id="closed-id"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         1, "", ""),
        (["ask", "--id", "q1", "--problem", "Again."], 2, "", "q1 is already used", ""),
    ], id="open-id"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q2", "--problem", "Ship it?", "--option", "x", "--option", "y",
          "--pick", "yes", "--detail", "r.md"], 0,
         1, "", ""),
        (["withdraw", "q2", "--reason", "moot  now"], 0,
         0, "", " withdrawn by orc: moot now"),
    ], id="withdraw"),
    pytest.param("orc", "", "", "- other | 2026-12-01 reader | Existing?\n", [
        (["ask", "--id", "q1", "--problem", "First?"], 0, 1, "", ""),
        (["answered", "q1", "fine"], 0, 0, "", " answered by orc: fine"),
        (["ask", "--id", "q2", "--problem", "Second?"], 0, 1, "", ""),
        (["withdraw", "q2", "--reason", "gone"], 0, 0, "", " withdrawn by orc: gone"),
    ], id="caller-count-with-unrelated-open"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q 1", "--problem", "We keep x."], 2, "",
         "codeteam-question: the id is letters, digits, '.', '_' and '-' only", ""),
    ], id="invalid-id"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "Ship it?", "--option", "x"], 2, "",
         "codeteam-question: a question gives at least two options (--option twice or more)", ""),
    ], id="one-option"),
    pytest.param("orc", "", "", "", [
        (["answered", "qX", "fine"], 2, "", "no open question qX", ""),
    ], id="not-open"),
    pytest.param("orc", "", "garbage\n", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "", "invalid memory backend", ""),
    ], id="invalid-backend-record"),
    pytest.param("orc", '[memory]\nbackend = "nope"\n', "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "", "nope", ""),
    ], id="invalid-backend-manifest"),
    pytest.param("orc", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 0,
         1, "", ""),
        (["list"], 0, "1 open question for the user", "", ""),
    ], id="list"),
    pytest.param("reader", "", "", "", [
        (["check"], 0, "0 in form, 0 not", "", ""),
    ], id="check-empty"),
    pytest.param("reader", "", "", "- q1 | 2026-12-01 Bob | Ok?\n- stray\n", [
        (["check"], 1, "not a question in form: - stray\n1 in form, 1 not", "", ""),
    ], id="check-stray"),
    pytest.param("reader", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "",
         ("codeteam-question: ask refused:", "[memory-access.security-reviewer]"), ""),
    ], id="reader-ask-refused"),
    pytest.param("Orchestrator", "", "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "",
         ("codeteam-question: ask refused:", "CODETEAM_SESSION=Orchestrator"), ""),
    ], id="alias-refused"),
    pytest.param("Conductor", '[seats]\norchestrator = "Conductor"\n', "", "", [
        (["ask", "--id", "q1", "--problem", "We keep x."], 2, "",
         ("codeteam-question: ask refused:", "CODETEAM_SESSION=Conductor"), ""),
    ], id="configured-alias-refused"),
    pytest.param("", "", "", "", [
        (["list"], 2, "", ("codeteam-question: list refused:", "CODETEAM_SESSION"), ""),
    ], id="no-seat-list-refused"),
    pytest.param("", "", "", "", [
        (["check"], 2, "", ("codeteam-question: check refused:", "CODETEAM_SESSION"), ""),
    ], id="no-seat-check-refused"),
    pytest.param("reader", "", "", "- q1 | 2026-12-01 Bob | Ok?\n", [
        (["answered", "q1", "fine"], 2, "",
         ("codeteam-question: answered refused:", "[memory-access.security-reviewer]"), ""),
    ], id="reader-answered-refused"),
    pytest.param("reader", "", "", "- q1 | 2026-12-01 Bob | Ok?\n", [
        (["withdraw", "q1", "--reason", "gone"], 2, "",
         ("codeteam-question: withdraw refused:", "[memory-access.security-reviewer]"), ""),
    ], id="withdraw-refused"),
])
def test_question_bin(tmp_path, setup_question, questions, steps) -> None:
    command, env = setup_question
    for args, code, stdout, stderr, closed in steps:
        result = subprocess.run(command + args, env=env, capture_output=True, text=True)
        assert result.returncode == code, result.stderr
        if isinstance(stdout, int):
            question_id = args[args.index("--id") + 1] if args[0] == "ask" else args[1]
            action = {"ask": "asked", "answered": "answered", "withdraw": "withdraw"}[args[0]]
            assert result.stdout.startswith(f"{question_id}: {action};")
            match = re.search(r"\b(\d+)\s*$", result.stdout)
            assert match and int(match.group(1)) == stdout
        elif stdout:
            assert all(line in result.stdout.splitlines() for line in stdout.splitlines())
        else:
            assert result.stdout == ""
        stderr = (stderr,) if isinstance(stderr, str) and stderr else stderr
        if stderr:
            assert all(text in result.stderr for text in stderr)
        else:
            assert result.stderr == ""
        assert "Traceback" not in result.stderr
        if closed:
            lines = [line for line in (tmp_path / "team/questions-closed.md").read_text().splitlines()
                     if line.startswith(f"- {args[1]} | ")]
            assert len(lines) == 1 and lines[0].endswith(closed)
            if args[0] == "withdraw" and not questions:
                assert " | Options: (a) x; (b) y | Recommend: yes | Detail: r.md | " in lines[0]
        if args == ["withdraw", "q2", "--reason", "gone"] and code == 0:
            assert (tmp_path / "team/questions.md").read_text() == questions
        if any(" refused:" in text for text in stderr):
            assert not (tmp_path / "team/ledger/memory-backend").exists()
            question_file = tmp_path / "team/questions.md"
            if questions:
                assert question_file.read_bytes() == questions.encode()
            else:
                assert not question_file.exists()
            assert not (tmp_path / "team/questions-closed.md").exists()
        if args == ["list"] and code == 0:
            assert re.search(r"(?m)^- q1 \| \d{4}-\d{2}-\d{2} orc \| We keep x\.$", result.stdout)
