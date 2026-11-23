"""Queue scans leave the job lock available to other clients."""
import errno
import fcntl
import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from zone_tool.claim_fallback import claim_fallback
from zone_tool.enqueue import enqueue


@pytest.mark.parametrize("operation,rival", [
    ("enqueue", False),
    ("claim_fallback", False),
    ("claim_fallback", True),
])
def test_queue_scan_does_not_hold_lock(tmp_path, operation, rival):
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "queued", "kind": "run", "class": "dev", "state": "queued", "submitted": 1,
           "key": "slot python", "command": ["true"], "worktree": str(tmp_path),
           "test_flags": ["--salt", "same"], "record": str(tmp_path / "record")}
    (q / "queued.json").write_text(json.dumps(job))
    if operation == "claim_fallback" and not rival:
        running = dict(job, ticket="running", state="running", pid=os.getpid())
        (q / "running.json").write_text(json.dumps(running))
    fifo = q / "zz-hold.json"
    os.mkfifo(fifo)

    with ThreadPoolExecutor(max_workers=1) as pool:
        if operation == "enqueue":
            future = pool.submit(enqueue, q, dict(job, ticket="new"), True)
        else:
            future = pool.submit(claim_fallback, q, "queued", "test", tmp_path / "record")
        while True:
            try:
                writer = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                break
            except OSError as exc:
                if exc.errno != errno.ENXIO:
                    raise
                assert not future.done(), "queue scan finished without reading the FIFO"
        try:
            fd = os.open(q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
            try:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                except BlockingIOError:
                    acquired = False
            finally:
                os.close(fd)
            assert acquired, "queue lock was held while scanning"
            if rival:
                fifo.unlink()
                (q / "other.json").write_text(json.dumps(dict(job, ticket="other")))
                assert claim_fallback(q, "other", "test", tmp_path / "record") is True
        finally:
            os.write(writer, b"{}")
            os.close(writer)
        result = future.result()

    if operation == "enqueue":
        assert result == ("queued", False)
        assert not (q / "new.json").exists()
    else:
        assert result is None
        assert json.loads((q / "queued.json").read_text())["state"] == "queued"
