# codechi:test zit
import json
import signal

import pytest

from dan.buildq.queue import Queue
from dan.buildq.slot.admission import same_build_running, write_job
from dan.paths.env_name import env_name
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
    path, _ = write_job(ports, tmp_path / "queue", "cargo", ["check"])
    assert json.loads(ports.files.read_text(path))["class"] == "dev"


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ((None, None, "Coord-land"), ("manual", None, "Coord-land")),
        (("review-sweep", "land", None), ("review-sweep", "land", None)),
        ((None, None, None), (None, None, None)),
    ],
    ids=["manual", "named-producer", "unknown"],
)
def test_slot_job_origin(ports, tmp_path, monkeypatch, values, expected):
    keys = (env_name("CODETEAM_JOB_SOURCE"), env_name("CODETEAM_JOB_ZONE"), env_name("CODETEAM_SESSION"))
    for key in keys:
        monkeypatch.delitem(ports.env, key, raising=False)
    for key, value in zip(keys, values):
        if value is not None:
            monkeypatch.setitem(ports.env, key, value)
    ports.git.init(str(tmp_path))
    path, _ = write_job(ports, tmp_path / "queue", "cargo", ["check"])
    row = json.loads(ports.files.read_text(path))
    assert (row["source"], row["zone"], row["session"]) == expected
    assert row["class"] == "dev"
    assert row["kind"] == "slot"


def test_job_without_origin_reads_null(ports, tmp_path):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    row = job("old", kind="slot")
    for key in ("source", "zone", "session"):
        row.pop(key, None)
    ports.files.write_atomic(q / "old.json", json.dumps(row))
    jobs = Queue(ports, q).all()
    assert [item["ticket"] for item in jobs] == ["old"]
    assert tuple(jobs[0].get(key) for key in ("source", "zone", "session")) == (None, None, None)
