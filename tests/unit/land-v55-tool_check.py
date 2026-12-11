import importlib
import json
from subprocess import CompletedProcess

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_tool_check_unit")


@pytest.mark.parametrize("check_exit,kind,paths,dirty,expected,recorded", [
    pytest.param(0, None, [], "", 0, True, id="clean"),
    pytest.param(4, "security", [], "", 0, True, id="security-only"),
    pytest.param(1, "quality", [], "", 1, True, id="quality"),
    pytest.param(3, None, [], "", 2, True, id="could-not-run"),
    pytest.param(0, None, ["app/f"], "", 0, False, id="paths-given"),
    pytest.param(0, None, [], " M app/f\n", 0, False, id="dirty"),
])
def test_tool_check(tmp_path, monkeypatch, check_exit, kind, paths, dirty, expected, recorded):
    team = setup.FakeTeam(cl, tmp_path)
    team.c = lambda key, default: ["check"] if key == "check_command" else default
    team.wo_file("w").write_text(json.dumps({"wo": "w", "tree": str(tmp_path), "paths": ["app"]}))
    findings = [] if kind is None else [{"severity": "error", "kind": kind, "path": "app/f",
                                         "line": 1, "rule": "r", "what": "bad"}]
    report = json.dumps({"exit": check_exit, "findings": findings})
    monkeypatch.setattr(cl, "check_command_run", lambda *args: CompletedProcess([], check_exit, report, ""))
    monkeypatch.setattr(cl, "tool_check_base", lambda *args: "base")
    monkeypatch.setattr(cl, "missing_root_files", lambda *args: [])
    monkeypatch.setattr(cl, "uncommitted", lambda *args, **kwargs: dirty)
    monkeypatch.setattr(cl, "runs_ccjin", lambda team: False)
    monkeypatch.setattr(cl, "git_stdout", lambda folder, *args: {"HEAD^{tree}": "T1", "HEAD": "C1"}[args[-1]])
    monkeypatch.setattr(cl, "own_diff_hash", lambda *args: "h" * 64)
    monkeypatch.setattr(cl, "record_tool_findings", lambda *args, **kwargs: [])
    monkeypatch.setattr(cl, "now", lambda: "2026-12-10T00:00:00Z")

    assert cl.tool_check(team, tmp_path, "w", paths) == expected
    record = team.dir / "checks" / "w.jsonl"
    if recorded:
        assert [json.loads(line) for line in record.read_text().splitlines()] == [{
            "tree": "T1", "commit": "C1", "own_diff": "hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh",
            "exit": expected, "time": "2026-12-10T00:00:00Z",
        }]
    else:
        assert not record.exists()
