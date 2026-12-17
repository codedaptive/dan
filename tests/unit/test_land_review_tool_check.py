# codechi:test zit
import json
from contextlib import nullcontext
from dan.fakes.team import RequestTeam

import pytest
from dan.landing.checks import command
from dan.landing.checks import record as results
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "check_exit,kind,paths,dirty,expected,recorded",
    [
        pytest.param(0, None, [], "", 0, True, id="clean"),
        pytest.param(4, "security", [], "", 0, True, id="security-only"),
        pytest.param(1, "quality", [], "", 1, True, id="quality"),
        pytest.param(3, None, [], "", 2, True, id="could-not-run"),
        pytest.param(0, None, ["app/f"], "", 0, False, id="paths-given"),
        pytest.param(0, None, [], " M app/f\n", 0, False, id="dirty"),
    ],
)
def test_tool_check(ports, tmp_path, monkeypatch, check_exit, kind, paths, dirty, expected, recorded):
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"check_command": ["check"]}}
    ports.files.write_text(team.wo_file("w"), json.dumps({"wo": "w", "tree": str(tmp_path), "paths": ["app"]}))
    findings = (
        []
        if kind is None
        else [{"severity": "error", "kind": kind, "path": "app/f", "line": 1, "rule": "r", "what": "bad"}]
    )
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
    monkeypatch.setattr(command, "record_tool_findings", lambda *args, **kwargs: [])

    assert command.tool_check(ports, team, tmp_path, "w", paths) == expected
    record = team.dir / "checks" / "w.jsonl"
    if recorded:
        assert [json.loads(line) for line in ports.files.read_text(record).splitlines()] == [
            {
                "tree": "T1",
                "commit": "C1",
                "own_diff": "hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh",
                "exit": expected,
                "time": "2026-12-10T00:00:00Z",
            }
        ]
    else:
        assert not ports.files.exists(record)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, command, 'missing_root_files')
    isolate(monkeypatch, results, 'git', 'now', 'uncommitted')
