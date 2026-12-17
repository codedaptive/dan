# codechi:test zit
import json
from pathlib import Path

from dan.buildq.slot.admission import same_build_running
from dan.testing.buildq import child


def test_same_build_running_counts_a_pid_it_cannot_signal(ports, tmp_path, monkeypatch):
    ports.cwd = Path("/worktree")
    ports.git.init(str(ports.cwd))
    pid = child(ports.proc, 0, 60)
    # Not this process's pid, which same_build_running skips.
    job = {"ticket": "a", "kind": "slot", "state": "running", "worktree": "/worktree",
           "command": ["cargo", "check"], "pid": pid}
    ports.files.write_atomic(tmp_path / "a.json", json.dumps(job))

    ports.proc.denied.add(pid)
    result = same_build_running(ports, tmp_path, "cargo", ["check"])
    assert result is not None and result["ticket"] == "a"
