# codechi:test zit
import json
from contextlib import nullcontext
from types import SimpleNamespace
from dan.fakes.team import RequestTeam

import pytest
from dan.landing.checks import command
from dan.landing.checks import record as results
from dan.landing.folders import checks as gate
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from landing_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "check_exit,kind,rule,path,extra_code,paths,dirty,expected,recorded",
    [
        pytest.param(0, None, "r", "app/f", False, [], "", 0, True, id="clean"),
        pytest.param(4, "security", "r", "app/f", False, [], "", 0, True, id="security-only"),
        pytest.param(1, "quality", "r", "app/f", False, [], "", 0, True, id="quality"),
        pytest.param(1, "quality", "tm-change-adds-comment-python", "app/f", False, [], "", 0, True, id="form-only"),
        pytest.param(1, "quality", "programs-run-only-in-procio", "tests/conftest.py", False, [], "", 0, True, id="test-code-rule"),
        pytest.param(1, "quality", "tm-change-adds-comment-python", "app/f", True, [], "", 0, True, id="form-plus-code"),
        pytest.param(3, None, "r", "app/f", False, [], "", 2, True, id="could-not-run"),
        pytest.param(0, None, "r", "app/f", False, ["app/f"], "", 0, False, id="paths-given"),
        pytest.param(0, None, "r", "app/f", False, [], " M app/f\n", 2, False, id="dirty"),
        pytest.param(4, "security", "r", "app/f", False, [], " M app/f\n", 2, False, id="dirty-security-only"),
    ],
)
def test_tool_check(ports, tmp_path, monkeypatch, capsys, check_exit, kind, rule, path, extra_code, paths, dirty, expected, recorded):
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"check_command": ["check"]}}
    ports.files.write_text(team.wo_file("w"), json.dumps({"wo": "w", "tree": str(tmp_path), "paths": ["app"]}))
    findings = (
        []
        if kind is None
        else [{"severity": "error", "kind": kind, "path": path, "line": 1, "rule": rule, "what": "bad"}]
    )
    if extra_code:
        findings.append({"severity": "error", "kind": "quality", "path": "app/g", "line": 2, "rule": "r", "what": "bad"})
    report = json.dumps({"exit": check_exit, "findings": findings})
    ports.proc.programs["check"] = lambda request: (0, Result(check_exit, report.encode()))
    for module in (command, results):
        monkeypatch.setattr(module, "tool_check_base", lambda *args: "base")
    ports.missing_root_files = lambda *args: []
    ports.uncommitted = lambda *args, **kwargs: dirty
    ports.file_lock = lambda path: nullcontext()
    ports.now = lambda: "2026-12-10T00:00:00Z"
    monkeypatch.setattr(
        results,
        "git_stdout",
        lambda deps, folder, *args: {"HEAD^{tree}": "T1", "HEAD": "C1", "base..HEAD": "", ".": "app/unexamined\0"}[
            args[-1]
        ],
    )
    monkeypatch.setattr(results, "own_diff_hash", lambda *args: "h" * 64)
    monkeypatch.setattr(results, "own_patch_hash", lambda *args: "p" * 64, raising=False)
    monkeypatch.setattr(command, "record_tool_findings", lambda *args, **kwargs: [])

    assert command.tool_check(ports, team, tmp_path, "w", paths) == expected
    record = team.dir / "checks" / "w.jsonl"
    if recorded:
        assert [json.loads(line) for line in ports.files.read_text(record).splitlines()] == [
            {
                "tree": "T1",
                "folder": str(tmp_path),
                "commit": "C1",
                "own_diff": "hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh",
                "own_patch": "p" * 64,
                "exit": expected,
                "mode": "check_command",
                "time": "2026-12-10T00:00:00Z",
            }
        ]
        monkeypatch.setattr(gate, "git", lambda deps, tree, *args: SimpleNamespace(stdout="T1\n"))
        rec = {"wo": "w", "tree": str(tmp_path)}
        if expected == 0:
            assert gate.require_tool_check(ports, team, rec)["exit"] == 0
        else:
            with pytest.raises(SystemExit) as refused:
                gate.require_tool_check(ports, team, rec)
            assert refused.value.code == 3
    else:
        assert not ports.files.exists(record)
        captured = capsys.readouterr()
        lines = captured.out.splitlines()
        if paths:
            assert "not recorded" in lines[-1]
            assert lines[-1] != "tool-check: clean"
        if dirty:
            assert captured.err == ""
            assert lines[-1].startswith("tool-check: REFUSED: the check could not run: result not recorded: ")
            assert not any(line.startswith(("tool-check: clean", "tool-check: passes ")) for line in lines)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, command, 'missing_root_files')
    isolate(monkeypatch, results, 'git', 'now', 'uncommitted')
