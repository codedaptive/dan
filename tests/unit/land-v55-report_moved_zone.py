import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_report_moved_zone", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_report_moved_zone_changed_delegates(monkeypatch, capsys):
    team = SimpleNamespace(m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    keep = Mock()
    monkeypatch.setattr(cl, "keep_moved_approval", keep, raising=False)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value=None))
    monkeypatch.setattr(cl, "save_approval", Mock())

    cl.report_moved_zone(team, "zone/web", move, "main", "webchange", Path("cfg"))

    keep.assert_called_once_with(team, "zone/web", move, "main", "webchange", Path("cfg"))
    team.notify.assert_not_called()
    cl.save_approval.assert_not_called()
    assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
