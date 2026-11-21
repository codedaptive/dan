"""Integrate moved-approval decisions with real approval-record reads."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_integration_keep_moved_approval", str(Path(__file__).resolve().parents[3] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class JjError(Exception):
    pass


@pytest.fixture
def state(monkeypatch, tmp_path):
    team = SimpleNamespace(repo=Path("repo"), dir=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    jj = SimpleNamespace(JjError=JjError, unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    folder = tmp_path / "approvals"
    folder.mkdir()
    (folder / "webchange.json").write_text(json.dumps({"reviewed": "R", "fix": "fix\n"}))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="webold"))
    monkeypatch.setattr(cl, "approval_record", Mock(wraps=cl.approval_record))
    # The real save_approval rereads approval_record, which would break the called-once assertion on it.
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, move, jj


@pytest.mark.parametrize("mode", ["recorded-fix", "changed-interdiff", "no-fix", "unchanged", "jj-error"],
                         ids=["recorded-fix", "changed-interdiff", "no-fix", "unchanged", "jj-error"])
def test_keep_moved_approval(state, capsys, mode):
    team, move, jj = state
    if mode == "changed-interdiff":
        jj.show.return_value = "fix\nextra\n"
    elif mode == "no-fix":
        (team.dir / "approvals" / "webchange.json").write_text("{}")
    elif mode == "unchanged":
        jj.unchanged_since.return_value = True
    elif mode == "jj-error":
        jj.unchanged_since.side_effect = jj.JjError("interdiff failed")
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    if mode in ("recorded-fix", "changed-interdiff", "no-fix"):
        cl.approval_record.assert_called_once_with(team, "webchange")
    else:
        cl.approval_record.assert_not_called()
    if mode in ("recorded-fix", "changed-interdiff"):
        jj.show.assert_called_once_with(team.repo, "webchange", config=Path("cfg"), approved="R")
    else:
        jj.show.assert_not_called()
    if mode == "recorded-fix":
        cl.save_approval.assert_called_once_with(team, "webchange", "webnew", "re-record-fix", "webold")
        team.notify.assert_not_called()
        assert capsys.readouterr() == ("re-recorded webchange webnew (moved, only the recorded fix since R)\n", "")
    elif mode == "unchanged":
        cl.save_approval.assert_called_once_with(team, "webchange", "webnew", "re-record", "webold")
        team.notify.assert_not_called()
        assert capsys.readouterr() == ("re-recorded webchange webnew (moved, no change since webold)\n", "")
    else:
        cl.save_approval.assert_not_called()
        team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
        assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
