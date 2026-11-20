"""Unit contracts for validation of finding and slow-follow-up fix identifiers."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader(
    "cl_check_fix_ids", os.environ.get("CODETEAM_LAND", str(ROOT / "bin" / "codeteam-land")))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(monkeypatch):
    team = SimpleNamespace(dir=Path("/unused"), manifest="team.toml")
    findings = {"f#1": {"id": "f#1", "state": "open"},
                "f#2": {"id": "f#2", "state": "closed"},
                "f#3": {"id": "f#3", "state": "dropped"}}
    find = Mock(side_effect=lambda team, fid: findings.get(fid))
    slow = Mock(return_value=[{"id": "slow#1", "state": "open"},
                              {"id": "slow#2", "state": "closed"}])
    monkeypatch.setattr(cl, "find_finding", find)
    monkeypatch.setattr(cl, "load_slow_tests", slow)
    return SimpleNamespace(team=team, find=find, slow=slow)


def test_open_finding_passes(unit):
    assert cl.check_fix_ids(unit.team, ["f#1"]) is None
    unit.find.assert_called_once_with(unit.team, "f#1")
    unit.slow.assert_not_called()


@pytest.mark.parametrize("fid", ["f#2", "f#3", "f#9"], ids=["closed", "dropped", "unknown"])
def test_non_open_finding_dies_with_message(unit, capsys, fid):
    with pytest.raises(SystemExit) as exc:
        cl.check_fix_ids(unit.team, [fid])
    assert exc.value.code == 5
    assert capsys.readouterr().err == f"--fixes {fid}: no open finding {fid} (codeteam-land team.toml findings --open)\n"


def test_open_slow_followup_passes(unit):
    assert cl.check_fix_ids(unit.team, ["slow#1"]) is None
    unit.slow.assert_called_once_with(unit.team)
    unit.find.assert_not_called()


@pytest.mark.parametrize("fid", ["slow#2", "slow#9"], ids=["closed", "unknown"])
def test_non_open_slow_followup_dies_with_message(unit, capsys, fid):
    with pytest.raises(SystemExit) as exc:
        cl.check_fix_ids(unit.team, [fid])
    assert exc.value.code == 5
    assert capsys.readouterr().err == f"--fixes {fid}: no open slow-tests follow-up {fid} (/unused/slow-tests.json)\n"


@pytest.mark.parametrize("fixes", [None, []], ids=["none", "empty"])
def test_no_ids_does_not_read(unit, fixes):
    assert cl.check_fix_ids(unit.team, fixes) is None
    unit.find.assert_not_called()
    unit.slow.assert_not_called()


def test_validation_stops_at_first_bad_id_in_order(unit, capsys):
    with pytest.raises(SystemExit) as exc:
        cl.check_fix_ids(unit.team, ["f#1", "f#2", "f#9"])
    assert exc.value.code == 5
    assert capsys.readouterr().err == "--fixes f#2: no open finding f#2 (codeteam-land team.toml findings --open)\n"
    assert unit.find.call_args_list == [call(unit.team, "f#1"), call(unit.team, "f#2")]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
