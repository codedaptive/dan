"""Command contracts for Kong's fix folder."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_fix_folder_unit", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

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
