"""Approval re-recording and removal hold the same lock."""
import importlib
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_integration_rerecord_under_approvals_lock", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("operation", ["rerecord", "drop"])
def test_approval_operations_under_lock(monkeypatch, tmp_path, operation):
    team = SimpleNamespace(dir=tmp_path, repo=Path("repo"), m={}, c=lambda key, default: default, notify=Mock())
    cl.save_approval(team, "web", "webold", "review", None)
    inside = False
    checks, saves, removals = [], [], []
    approved_commit, save_approval, unlink = cl.approved_commit, cl.save_approval, Path.unlink

    @contextmanager
    def recording_lock(_team):
        nonlocal inside
        inside = True
        try:
            yield
        finally:
            inside = False

    def check(*args, **kwargs):
        checks.append(inside)
        return approved_commit(*args, **kwargs)

    def save(*args, **kwargs):
        saves.append(inside)
        return save_approval(*args, **kwargs)

    def remove(path, *args, **kwargs):
        removals.append(inside)
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    if operation == "rerecord":
        monkeypatch.setattr(cl, "approved_commit", Mock(side_effect=check))
        monkeypatch.setattr(cl, "save_approval", Mock(side_effect=save))
        cl.report_moved_zone(team, "zone/web", SimpleNamespace(status="moved", squash="unchanged", squash_commit="webnew", conflicts={}),
                             "main", "webchange", "webold", Path("cfg"))
        assert checks == [True]
        assert saves == [True]
        assert approved_commit(team, "web", "webnew") == "webnew"
    else:
        monkeypatch.setattr(Path, "unlink", remove)
        cl.drop_approval(team, "web", "webold")
        assert removals == [True]
        assert approved_commit(team, "web", "webold") is None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
