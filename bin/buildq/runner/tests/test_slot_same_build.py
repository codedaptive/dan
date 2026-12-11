import json
import os
import subprocess
from types import SimpleNamespace


def test_same_build_running_counts_a_pid_it_cannot_signal(slot, tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="/worktree\n"))
    # Not this process's pid, which same_build_running skips.
    job = {"ticket": "a", "kind": "slot", "state": "running", "worktree": "/worktree",
           "command": ["cargo", "check"], "pid": os.getpid() + 1}
    (tmp_path / "a.json").write_text(json.dumps(job))

    def permission_denied(pid, signal):
        raise PermissionError

    monkeypatch.setattr(os, "kill", permission_denied)
    result = slot.same_build_running(tmp_path, "cargo", ["check"])
    assert result is not None and result["ticket"] == "a"
