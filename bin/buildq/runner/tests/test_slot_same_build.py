import json
import os
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("pid_offset", [pytest.param(1, id="other-user")])
def test_same_build_running(slot, tmp_path, monkeypatch, pid_offset):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="/worktree\n"))
    job = {"ticket": "a", "kind": "slot", "state": "running", "worktree": "/worktree",
           "command": ["cargo", "check"], "pid": os.getpid() + pid_offset}
    (tmp_path / "a.json").write_text(json.dumps(job))

    def permission_denied(pid, signal):
        raise PermissionError

    monkeypatch.setattr(os, "kill", permission_denied)
    result = slot.same_build_running(tmp_path, "cargo", ["check"])
    assert result is not None and result["ticket"] == "a"
