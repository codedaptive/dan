"""Command contracts for Kong's fix folder."""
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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
