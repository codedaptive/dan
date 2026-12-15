import json
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import checks
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("rows,ccjin,expected", [
    pytest.param([], False, None, id="no-record"),
    pytest.param([{"tree": "T0", "exit": 0}], False, None, id="other-tree"),
    pytest.param([{"tree": "T1", "exit": 0}, {"tree": "T1", "exit": 1}], False, None,
                 id="newest-fails"),
    pytest.param([{"tree": "T1", "exit": 0}], False, {"tree": "T1", "exit": 0}, id="passing"),
    pytest.param([{"tree": "T1", "exit": 1}, {"tree": "T1", "exit": 0}], False,
                 {"tree": "T1", "exit": 0}, id="newest-passes"),
    pytest.param([{"tree": "T0", "exit": 0}], True, {"tree": "T0", "exit": 0}, id="receipts-apart"),
    pytest.param([{"tree": "T0", "exit": 0}], False, None, id="receipts-apart-no-ccjin"),
])
def test_require_tool_check(tmp_path, monkeypatch, capsys, rows, ccjin, expected):
    ports = folder_case(tmp_path)
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"root_files": ["jin.toml"] if ccjin else []}}
    team.manifest = tmp_path / "team.toml"
    if rows:
        ports.files.ensure_folder(team.dir / "checks")
        ports.files.write(team.dir / "checks/w.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    ports.git = lambda folder, *args, **kwargs: SimpleNamespace(
        stdout="T1\n", returncode=0 if args == (
            "diff", "--quiet", "T0", "T1", "--", ".", ":(exclude)validation/jin") else 1)

    if expected is None:
        with pytest.raises(SystemExit) as exc:
            checks.require_tool_check(ports, team, {"wo": "w", "tree": str(tmp_path)})
        assert exc.value.code == 3
        assert "tool-check --wo w" in capsys.readouterr().out
    else:
        assert checks.require_tool_check(ports, team, {"wo": "w", "tree": str(tmp_path)}) == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, checks, 'git')
