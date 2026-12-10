"""Command contracts for Kong's fix folder."""
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")


cl = setup.load_entry("cl_fix_folder_unit")

CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"


def test_parser_dispatches_fix_folder(monkeypatch):
    team = object()
    dispatch = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_fix_folder", dispatch)
    cl.main(["manifest.toml", "fix-folder", CHANGE])
    dispatch.assert_called_once()
    received_team, args = dispatch.call_args.args
    assert received_team is team
    assert args.change == CHANGE


def test_fix_folder_removal_commands(tmp_path, monkeypatch, capsys):
    team = SimpleNamespace(root=tmp_path / "team", repo=tmp_path / "repo", m={"guard": "Kong"},
                           c=Mock(return_value="GuardOverride"))
    name = "fix-ytqvnlltkqmx"
    folder = team.root / "exchange" / "GuardOverride" / name
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "guard_ledger", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_at_commit", Mock(return_value="app"))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app/src"]))
    monkeypatch.setattr(cl.codeteam_jj, "current_commit", Mock(return_value=(CHANGE, "a" * 40)))
    monkeypatch.setattr(cl.codeteam_jj, "fix_folder", Mock(return_value=(CHANGE, "a" * 40, folder, name)))

    cl.cmd_fix_folder(team, SimpleNamespace(change=CHANGE))
    output = capsys.readouterr().out
    assert any("approve " in line and f"--with-fix {name}" in line for line in output.splitlines())
    assert f"fold app --fix {name}" in output
    assert "ccwuji folder remove" not in output
    assert "ccwuji save" not in output


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
