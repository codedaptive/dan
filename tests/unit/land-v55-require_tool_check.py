import importlib
import json
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_require_tool_check_unit")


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
    team = setup.FakeTeam(cl, tmp_path)
    team.manifest = tmp_path / "team.toml"
    if rows:
        (team.dir / "checks").mkdir()
        (team.dir / "checks" / "w.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    monkeypatch.setattr(cl, "runs_ccjin", lambda team: ccjin)
    monkeypatch.setattr(cl, "git", lambda folder, *args, **kwargs: SimpleNamespace(
        stdout="T1\n", returncode=0 if args == (
            "diff", "--quiet", "T0", "T1", "--", ".", ":(exclude)validation/jin") else 1))

    if expected is None:
        with pytest.raises(SystemExit) as exc:
            cl.require_tool_check(team, {"wo": "w", "tree": str(tmp_path)})
        assert exc.value.code == 3
        assert "tool-check --wo w" in capsys.readouterr().out
    else:
        assert cl.require_tool_check(team, {"wo": "w", "tree": str(tmp_path)}) == expected
