import importlib
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_cmd_tool_check")


@pytest.fixture
def setup(monkeypatch, tmp_path):
    top = tmp_path / "top"
    top.mkdir()
    (top / "tao.toml").write_text("")
    repo = tmp_path / "repo"
    repo.mkdir()
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=str(top) + "\n", stderr=""))
    cctao = Mock(return_value=SimpleNamespace(returncode=0, stdout='{"exit":0,"findings":[]}', stderr=""))
    recorder = Mock(return_value=["W#1"])
    key = Mock(return_value="W")
    base = Mock(return_value="base-sha")
    monkeypatch.setattr(cl, "tool_check_base", base, raising=False)
    monkeypatch.setattr(cl.subprocess, "run", git)
    monkeypatch.setattr(cl, "cctao_check_run", cctao, raising=False)
    monkeypatch.setattr(cl, "tool_check_key", key, raising=False)
    monkeypatch.setattr(cl, "record_tool_findings", recorder)
    team = SimpleNamespace(repo=repo, c=lambda key, default: default)
    return SimpleNamespace(git=git, cctao=cctao, recorder=recorder, key=key, base=base, top=top, team=team, args=SimpleNamespace(wo=None, paths=["app/a.py"]))


def invoke(s):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_tool_check(s.team, s.args)
    return exc.value.code


@pytest.mark.parametrize("code,expected", [(0, 0), (1, 1), (3, 2), (4, 0), (5, 2), (-9, 2)])
def test_exit_code_mapping_and_recorder(setup, capsys, code, expected):
    report = json.dumps({"exit": code, "findings": []})
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="cctao stderr")
    assert invoke(setup) == expected
    output = capsys.readouterr()
    assert output.err == ""
    if code in (1, 4):
        setup.key.assert_called_once_with(setup.team, setup.top, None)
        setup.recorder.assert_called_once_with(setup.team, report, "W", rules="tao.toml")
        assert output.out.splitlines()[-1].startswith("tool-check: REFUSED" if code == 1 else "tool-check: passes")
    elif code == 0:
        setup.recorder.assert_not_called()
        assert output.out == "tool-check: clean\n"
    else:
        setup.recorder.assert_not_called()
        assert output.out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
        assert "cctao stderr" in output.out
    setup.git.assert_called_once_with(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    setup.base.assert_called_once_with(setup.team, setup.top)
    setup.cctao.assert_called_once_with(setup.top, ["app/a.py"], "tao.toml", "base-sha")


@pytest.mark.parametrize("code, report", [
    pytest.param(4, '{"exit":0}', id="mismatch"),
    pytest.param(1, '{"exit":true}', id="boolean"),
    pytest.param(1, '[]', id="list"),
    pytest.param(1, 'not json', id="invalid-json"),
    pytest.param(0, 'not json', id="zero-invalid-json"),
    pytest.param(0, '[]', id="zero-list"),
    pytest.param(0, '{"exit": 4}', id="zero-mismatch"),
    pytest.param(6, 'not json', id="six-invalid-json"),
    pytest.param(6, '[]', id="six-list"),
    pytest.param(6, '{"exit":4,"findings":[],"covers_nothing":[{"rule":"empty"}]}', id="six-mismatch"),
    pytest.param(6, '{"exit":true,"findings":[],"covers_nothing":[{"rule":"empty"}]}', id="six-boolean"),
    pytest.param(6, '{"exit":6,"findings":[]}', id="six-covers-nothing-missing"),
    pytest.param(6, '{"exit":6,"findings":[],"covers_nothing":[]}', id="six-covers-nothing-empty"),
    *[pytest.param(6, json.dumps({"exit": 6, "findings": findings, "covers_nothing": [{"rule": "empty", "engine": "ruff"}]}),
                   id=row_id) for row_id, findings in [
        ("six-quality-error", [{"severity": "error", "path": "app/a.py", "line": 7, "rule": "r1", "what": "bad", "kind": "quality"}]),
        ("six-quality-error-null-line", [{"severity": "error", "path": "app/a.py", "line": None, "rule": "r1", "what": "bad", "kind": "quality"}]),
        ("six-security-then-quality", [
            {"severity": "error", "path": "app/a.py", "line": 3, "rule": "s1", "what": "leak", "kind": "security"},
            {"severity": "error", "path": "app/b.py", "line": 7, "rule": "q1", "what": "bad", "kind": "quality"}]),
    ]],
])
def test_bad_report_cannot_run(setup, capsys, code, report):
    """A bad report prints cctao's output and refuses without recording."""
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="diagnostic")
    assert invoke(setup) == 2
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()
    lines = capsys.readouterr().out.splitlines()
    assert lines[:-1] == [f"  {report}", "  diagnostic"]
    assert lines[-1].startswith("tool-check: REFUSED: the check could not run: ")


@pytest.mark.parametrize("code,error", [(4, ValueError("bad report")), (1, ValueError("bad report")), (1, OSError("disk"))], ids=["security-value", "quality-value", "quality-oserror"])
def test_recorder_failure_cannot_run(setup, capsys, code, error):
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=json.dumps({"exit": code, "findings": []}), stderr="diagnostic")
    setup.recorder.side_effect = error
    assert invoke(setup) == 2
    assert "tool-check: REFUSED: the check could not run: " in capsys.readouterr().out


def test_key_failure_cannot_run(setup, capsys):
    setup.cctao.return_value = SimpleNamespace(returncode=4, stdout=json.dumps({"exit": 4, "findings": []}), stderr="")
    setup.key.side_effect = OSError("land/wo unreadable")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1].startswith("tool-check: REFUSED: the check could not run: ")
    assert "land/wo unreadable" in lines[-1]


@pytest.mark.parametrize("failure", [SimpleNamespace(returncode=1, stdout="", stderr="bad git"), subprocess.TimeoutExpired("git", 60), OSError("no git")], ids=["nonzero", "timeout", "oserror"])
def test_git_failure_cannot_run(setup, capsys, failure):
    if isinstance(failure, Exception):
        setup.git.side_effect = failure
    else:
        setup.git.return_value = failure
    assert invoke(setup) == 2
    setup.cctao.assert_not_called()
    setup.recorder.assert_not_called()
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


def test_cctao_runtime_error_cannot_run(setup, capsys):
    setup.cctao.side_effect = RuntimeError("cctao missing")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    assert "cctao missing" in capsys.readouterr().out


@pytest.mark.parametrize("missing_rules,missing_root,code,stdout,exit_code,expected,cctao_called", [
    pytest.param(False, False, 2, "error: rules file not found", 2, [
        "  error: rules file not found",
        "tool-check: REFUSED: the check could not run: cctao exited 2",
    ], True, id="cctao-stdout-reason"),
    pytest.param(True, False, 0, '{"exit":0,"findings":[]}', 2, [
        "tool-check: REFUSED: the check could not run: tao.toml missing at the repository top",
    ], False, id="missing-rules"),
    pytest.param(False, True, 0, '{"exit":0,"findings":[]}', 0, [
        "tool-check: {top} lacks .gitignore that the repo has",
        "tool-check: clean",
    ], True, id="missing-root-file"),
    pytest.param(True, True, 0, '{"exit":0,"findings":[]}', 2, [
        "tool-check: {top} lacks .gitignore that the repo has",
        "tool-check: REFUSED: the check could not run: tao.toml missing at the repository top",
    ], False, id="missing-rules-and-root"),
])
def test_could_not_run_says_why(setup, capsys, missing_rules, missing_root, code, stdout, exit_code, expected, cctao_called):
    if missing_rules:
        (setup.top / "tao.toml").unlink()
    if missing_root:
        (setup.team.repo / ".gitignore").write_text("*.pyc\n")
        setup.team.c = lambda key, default: [".gitignore"] if key == "root_files" else default
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=stdout, stderr="")
    assert invoke(setup) == exit_code
    lines = capsys.readouterr().out.splitlines()
    assert lines == [line.replace("{top}", str(setup.top)) for line in expected]
    if cctao_called:
        setup.cctao.assert_called_once()
    else:
        setup.cctao.assert_not_called()


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_output_tail_is_limited_to_last_twelve_lines(setup, capsys, stream):
    output = "\n".join(f"line-{i}" for i in range(15))
    setup.cctao.return_value = SimpleNamespace(returncode=5, stdout=output if stream == "stdout" else "", stderr=output if stream == "stderr" else "")
    assert invoke(setup) == 2
    lines = capsys.readouterr().out.splitlines()
    assert "  line-2" not in lines
    assert all(f"  line-{i}" in lines for i in range(3, 15))
    assert lines[-1] == "tool-check: REFUSED: the check could not run: cctao exited 5"


def test_exit_six_records_and_prints_uncovered_rules(setup, capsys):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty1","engine":"ruff"},{"rule":"empty2","engine":"ruff"}]}'
    setup.args.wo = "wo-123"
    setup.team.c = lambda key, default: "tools/rules.toml" if key == "check_rules" else default
    (setup.top / "tools").mkdir()
    (setup.top / "tools/rules.toml").write_text("")
    setup.cctao.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ["W#1", "W#2"]
    def key_before_recording(team, top, wo):
        setup.recorder.assert_not_called()
        return "W"
    setup.key.side_effect = key_before_recording

    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "tools/rules.toml Reason: empty1 covers nothing (rule-file)",
        "tools/rules.toml Reason: empty2 covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
    ]
    setup.key.assert_called_once_with(setup.team, setup.top, "wo-123")
    (team, recorded, key), kwargs = setup.recorder.call_args
    assert (team, json.loads(recorded), key, kwargs) == (setup.team, json.loads(report), "W", {"rules": "tools/rules.toml"})


@pytest.mark.parametrize("report, ids, expected", [
    pytest.param(json.dumps({"exit": 6, "findings": [
        {"severity": "error", "path": "app/a.py", "line": None, "rule": "s1", "what": "leak", "kind": "security"},
    ], "covers_nothing": [{"rule": "empty", "engine": "ruff"}]}), ["W#1", "W#2"], [
        "app/a.py Reason: s1 leak (security)",
        "tao.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
    ], id="security"),
    pytest.param('{"exit":6,"findings":[{"severity":"warning","path":"app/w.py","line":4,"rule":"w1","what":"warn","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}', ["W#1"], [
        "tao.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1)",
    ], id="warning"),
    pytest.param('{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty"}]}', [], [
        "tao.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: none new)",
    ], id="no-new-ids"),
])
def test_exit_six_records_and_prints(setup, capsys, report, ids, expected):
    setup.cctao.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ids
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == expected
    setup.recorder.assert_called_once_with(setup.team, report, "W", rules="tao.toml")


@pytest.mark.parametrize("code, report, exit_code, lines", [
    pytest.param(1, json.dumps({"exit": 1, "findings": [
        {"severity": "error", "path": "app/a.py", "line": 7, "rule": "q1", "what": "bad", "kind": "quality"},
        {"severity": "warning", "path": "x", "line": 2, "rule": "w", "what": "warn", "kind": "quality"},
        {"severity": "error", "path": "app/b.py", "line": 9, "rule": "s1", "what": "leak", "kind": "security"}]}), 1, [
        "app/a.py:7 Reason: q1 bad (quality)",
        "app/b.py:9 Reason: s1 leak (security)",
        "tool-check: REFUSED: cctao found a quality error (recorded: W#1)",
    ], id="report-order-errors-only"),
    pytest.param(1, '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"q1","what":"bad","kind":"quality"}]}', 1, [
        "app/a.py Reason: q1 bad (quality)",
        "tool-check: REFUSED: cctao found a quality error (recorded: W#1)",
    ], id="quality-null-line"),
    pytest.param(1, '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":7,"rule":"q1","what":"bad","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}', 1, [
        "app/a.py:7 Reason: q1 bad (quality)",
        "tao.toml Reason: empty covers nothing (rule-file)",
        "tool-check: REFUSED: cctao found a quality error (recorded: W#1)",
    ], id="quality-uncovered"),
    pytest.param(4, '{"exit":4,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"s1","what":"leak","kind":"security"}],"covers_nothing":[{"rule":"empty"}]}', 0, [
        "app/a.py Reason: s1 leak (security)",
        "tao.toml Reason: empty covers nothing (rule-file)",
        "tool-check: passes with security findings only (recorded: W#1)",
    ], id="security-null-line-uncovered"),
])
def test_tool_check_prints_findings(setup, capsys, code, report, exit_code, lines):
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="")
    assert invoke(setup) == exit_code
    assert capsys.readouterr().out.splitlines() == lines


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
