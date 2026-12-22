# codechi:test zit
import json
import signal

from dan.buildq.slot.admission import same_build_running, write_job
from dan.testing.buildq import child, job


def test_same_build(ports, tmp_path):
    ports.git.init(str(tmp_path))
    pid = child(ports.proc, 0, 30)
    row = job("a", kind="slot", state="running", worktree=str(tmp_path), submitted=ports.clock.now(),
              command=["cargo", "check"], pid=pid)
    ports.files.write_atomic(tmp_path / "a.json", json.dumps(row))
    assert same_build_running(ports, tmp_path, "cargo", ["check"])["ticket"] == "a"
    assert same_build_running(ports, tmp_path, "cargo", ["test"]) is None
    ports.proc.signal(pid, signal.SIGKILL)
    assert same_build_running(ports, tmp_path, "cargo", ["check"]) is None


def test_slot_job_dev_ignores_tree_class(ports, tmp_path):
    ports.git.init(str(tmp_path))
    ports.files.ensure_folder(tmp_path / ".git")
    ports.files.write_atomic(tmp_path / ".git/codeteam-class", "pre\n")
    path = write_job(ports, tmp_path / "queue", "cargo", ["check"])
    assert json.loads(ports.files.read_text(path))["class"] == "dev"
