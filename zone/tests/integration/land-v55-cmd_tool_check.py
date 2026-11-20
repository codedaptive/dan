import importlib.machinery
import importlib.util
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_cmd_tool_check", str(Path(__file__).resolve().parents[3] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch, tmp_path):
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=str(tmp_path) + "\n", stderr=""))
    tm = Mock(return_value=SimpleNamespace(returncode=0, stdout='{"exit":0,"findings":[]}', stderr=""))
    recorder = Mock(return_value=["W#1"])
    key = Mock(return_value="W")
    monkeypatch.setattr(cl.subprocess, "run", git)
    monkeypatch.setattr(cl, "tm_check_run", tm, raising=False)
    monkeypatch.setattr(cl, "tool_check_key", key, raising=False)
    monkeypatch.setattr(cl, "record_tool_findings", recorder)
    return SimpleNamespace(git=git, tm=tm, recorder=recorder, key=key, top=tmp_path, team=object(), args=SimpleNamespace(wo=None, paths=["app/a.py"]))


def invoke(s):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_tool_check(s.team, s.args)
    return exc.value.code


@pytest.mark.parametrize("code,expected", [(0, 0), (1, 1), (2, 2), (3, 2), (4, 0), (5, 2), (6, 2), (-9, 2)])
def test_exit_code_mapping_and_recorder(setup, capsys, code, expected):
    report = json.dumps({"exit": code, "findings": []})
    setup.tm.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="tm stderr")
    assert invoke(setup) == expected
    output = capsys.readouterr()
    assert output.err == ""
    if code in (1, 4):
        setup.key.assert_called_once_with(setup.team, setup.top, None)
        setup.recorder.assert_called_once_with(setup.team, report, "W")
        assert output.out.splitlines()[-1].startswith("tool-check: REFUSED" if code == 1 else "tool-check: passes")
    elif code == 0:
        setup.recorder.assert_not_called()
        assert output.out == "tool-check: clean\n"
    else:
        setup.recorder.assert_not_called()
        assert output.out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
        assert "tm stderr" in output.out
    setup.git.assert_called_once_with(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    setup.tm.assert_called_once_with(setup.top, ["app/a.py"])


@pytest.mark.parametrize("code,report", [(4, '{"exit":0}'), (1, '{"exit":true}'), (1, '[]'), (1, 'not json')], ids=["mismatch", "boolean", "list", "invalid-json"])
def test_bad_report_cannot_run(setup, capsys, code, report):
    setup.tm.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="diagnostic")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    assert "diagnostic" in capsys.readouterr().out


@pytest.mark.parametrize("report", ["not json", "[]", '{"exit": 4}'], ids=["invalid-json", "list", "mismatch"])
def test_exit_zero_with_bad_report_cannot_run(setup, capsys, report):
    setup.tm.return_value = SimpleNamespace(returncode=0, stdout=report, stderr="diagnostic")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    out = capsys.readouterr().out
    assert "tool-check: clean" not in out
    assert out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


@pytest.mark.parametrize("code,error", [(4, ValueError("bad report")), (1, ValueError("bad report")), (1, OSError("disk"))], ids=["security-value", "quality-value", "quality-oserror"])
def test_recorder_failure_cannot_run(setup, capsys, code, error):
    setup.tm.return_value = SimpleNamespace(returncode=code, stdout=json.dumps({"exit": code, "findings": []}), stderr="diagnostic")
    setup.recorder.side_effect = error
    assert invoke(setup) == 2
    assert "tool-check: REFUSED: the check could not run: " in capsys.readouterr().out


def test_key_failure_cannot_run(setup, capsys):
    setup.tm.return_value = SimpleNamespace(returncode=4, stdout=json.dumps({"exit": 4, "findings": []}), stderr="")
    setup.key.side_effect = OSError("land/wo unreadable")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1].startswith("tool-check: REFUSED: the check could not run: ")
    assert "land/wo unreadable" in lines[-1]


def test_findings_print_in_report_order_only_errors(setup, capsys):
    findings = [{"severity": "error", "path": "app/a.py", "line": 7, "rule": "q1", "what": "bad", "kind": "quality"},
                {"severity": "warning", "path": "x", "line": 2, "rule": "w", "what": "warn", "kind": "quality"},
                {"severity": "error", "path": "app/b.py", "line": 9, "rule": "s1", "what": "leak", "kind": "security"}]
    setup.tm.return_value = SimpleNamespace(returncode=1, stdout=json.dumps({"exit": 1, "findings": findings}), stderr="")
    assert invoke(setup) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["app/a.py:7 Reason: q1 bad (quality)", "app/b.py:9 Reason: s1 leak (security)"]
    assert lines[-1].startswith("tool-check: REFUSED")


@pytest.mark.parametrize("failure", [SimpleNamespace(returncode=1, stdout="", stderr="bad git"), subprocess.TimeoutExpired("git", 60), OSError("no git")], ids=["nonzero", "timeout", "oserror"])
def test_git_failure_cannot_run(setup, capsys, failure):
    if isinstance(failure, Exception):
        setup.git.side_effect = failure
    else:
        setup.git.return_value = failure
    assert invoke(setup) == 2
    setup.tm.assert_not_called()
    setup.recorder.assert_not_called()
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


def test_tm_runtime_error_cannot_run(setup, capsys):
    setup.tm.side_effect = RuntimeError("tm missing")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    assert "tm missing" in capsys.readouterr().out


def test_stderr_tail_is_limited_to_last_twelve_lines(setup, capsys):
    setup.tm.return_value = SimpleNamespace(returncode=5, stdout="", stderr="\n".join(f"line-{i}" for i in range(15)))
    assert invoke(setup) == 2
    out = capsys.readouterr().out
    assert "line-2\n" not in out
    assert all(f"line-{i}" in out for i in range(3, 15))


def test_exit_six_records_and_prints_uncovered_rules(setup, capsys):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty1","engine":"ruff"},{"rule":"empty2","engine":"ruff"}]}'
    setup.args.wo = "wo-123"
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ["W#1", "W#2"]
    def key_before_recording(team, top, wo):
        setup.recorder.assert_not_called()
        return "W"
    setup.key.side_effect = key_before_recording

    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "temperare.toml Reason: empty1 covers nothing (rule-file)",
        "temperare.toml Reason: empty2 covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
    ]
    setup.key.assert_called_once_with(setup.team, setup.top, "wo-123")
    setup.recorder.assert_called_once_with(setup.team, report, "W")


def test_exit_six_with_security_error_records_and_passes(setup, capsys):
    report = json.dumps({"exit": 6, "findings": [
        {"severity": "error", "path": "app/a.py", "line": None, "rule": "s1", "what": "leak", "kind": "security"},
    ], "covers_nothing": [{"rule": "empty", "engine": "ruff"}]})
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ["W#1", "W#2"]
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "app/a.py Reason: s1 leak (security)",
        "temperare.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
    ]
    setup.recorder.assert_called_once_with(setup.team, report, "W")


@pytest.mark.parametrize("line", [7, None], ids=["line", "null-line"])
def test_exit_six_with_quality_error_cannot_run_or_record(setup, capsys, line):
    report = json.dumps({"exit": 6, "findings": [
        {"severity": "error", "path": "app/a.py", "line": line, "rule": "r1", "what": "bad", "kind": "quality"},
    ], "covers_nothing": [{"rule": "empty", "engine": "ruff"}]})
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    assert invoke(setup) == 2
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


def test_exit_six_security_then_quality_error_cannot_run_or_record(setup, capsys):
    report = json.dumps({"exit": 6, "findings": [
        {"severity": "error", "path": "app/a.py", "line": 3, "rule": "s1", "what": "leak", "kind": "security"},
        {"severity": "error", "path": "app/b.py", "line": 7, "rule": "q1", "what": "bad", "kind": "quality"},
    ], "covers_nothing": [{"rule": "empty", "engine": "ruff"}]})
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    assert invoke(setup) == 2
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


def test_exit_six_does_not_print_warnings(setup, capsys):
    report = '{"exit":6,"findings":[{"severity":"warning","path":"app/w.py","line":4,"rule":"w1","what":"warn","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}'
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "temperare.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1)",
    ]
    setup.recorder.assert_called_once_with(setup.team, report, "W")


def test_exit_six_with_no_new_recorded_ids(setup, capsys):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty"}]}'
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = []
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "temperare.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: none new)",
    ]
    setup.recorder.assert_called_once_with(setup.team, report, "W")


@pytest.mark.parametrize("report", [
    '{"exit":6,"findings":[]}',
    '{"exit":6,"findings":[],"covers_nothing":[]}',
], ids=["missing", "empty"])
def test_exit_six_without_uncovered_rules_cannot_run(setup, capsys, report):
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    assert invoke(setup) == 2
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()


def test_exit_one_null_line_prints_without_colon(setup, capsys):
    report = '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"q1","what":"bad","kind":"quality"}]}'
    setup.tm.return_value = SimpleNamespace(returncode=1, stdout=report, stderr="")
    assert invoke(setup) == 1
    assert capsys.readouterr().out.splitlines() == [
        "app/a.py Reason: q1 bad (quality)",
        "tool-check: REFUSED: tm found a quality error (recorded: W#1)",
    ]


def test_exit_one_prints_uncovered_rules_after_errors(setup, capsys):
    report = '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":7,"rule":"q1","what":"bad","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}'
    setup.tm.return_value = SimpleNamespace(returncode=1, stdout=report, stderr="")
    assert invoke(setup) == 1
    assert capsys.readouterr().out.splitlines() == [
        "app/a.py:7 Reason: q1 bad (quality)",
        "temperare.toml Reason: empty covers nothing (rule-file)",
        "tool-check: REFUSED: tm found a quality error (recorded: W#1)",
    ]


def test_exit_four_prints_uncovered_rules_after_null_line_error(setup, capsys):
    report = '{"exit":4,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"s1","what":"leak","kind":"security"}],"covers_nothing":[{"rule":"empty"}]}'
    setup.tm.return_value = SimpleNamespace(returncode=4, stdout=report, stderr="")
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "app/a.py Reason: s1 leak (security)",
        "temperare.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with security findings only (recorded: W#1)",
    ]


@pytest.mark.parametrize("report", [
    'not json', '[]', '{"exit":4,"findings":[],"covers_nothing":[{"rule":"empty"}]}',
    '{"exit":true,"findings":[],"covers_nothing":[{"rule":"empty"}]}',
], ids=["invalid-json", "list", "mismatch", "boolean"])
def test_exit_six_with_bad_report_cannot_run(setup, capsys, report):
    setup.tm.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    assert invoke(setup) == 2
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
