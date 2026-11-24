"""Setup for zone-tool's integration tests."""
import errno
import fcntl
import json
import os
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest


@pytest.fixture
def unresponsive_runner(cli_repo):
    """A scratch queue with a stale runner beat and its runner lock held."""
    _, env, _, _ = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_STALE="1", CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="0.5",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", ZONE_CHECK="0")
    (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time() - 100}))
    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield queue


@pytest.fixture
def fake_clock_cli(tmp_path):
    """A CLI launcher with an advancing clock, an optional busy-job release and an optional late runner beat."""
    shim = tmp_path / "clock_cli.py"
    shim.write_text('''\
import atexit
import json
import runpy
import sys
import time
from pathlib import Path

tool, beat_path, elapsed_path, busy_path, beat_offset, release_at, beat_at = sys.argv[1:8]
sys.argv = [tool, *sys.argv[8:]]
start = time.time()
now = [start]
busy = Path(busy_path)
beat = Path(beat_path)
if not beat_at:
    beat.write_text(json.dumps({"beat": start - float(beat_offset)}))

def sleep(seconds):
    global beat_at
    now[0] += seconds
    if beat_at and now[0] - start >= float(beat_at):
        beat.write_text(json.dumps({"beat": now[0]}))
        beat_at = ""
    if release_at and now[0] - start >= float(release_at):
        job = json.loads(busy.read_text())
        if job["state"] == "running":
            job["state"] = "done"
            busy.write_text(json.dumps(job))

time.time = lambda: now[0]
time.sleep = sleep
atexit.register(lambda: Path(elapsed_path).write_text(str(now[0] - start)))
runpy.run_path(tool, run_name="__main__")
''')
    return shim


# Queue-scan lock setup: a queue whose scan blocks on a FIFO, so a test can probe the lock mid-scan.
@pytest.fixture
def held_queue(tmp_path):
    """Build a queue with one queued job (plus a running one for an unrivalled claim) and a FIFO job file."""
    def build(operation, rival):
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
        return q, job, fifo
    return build


@pytest.fixture
def held_scan():
    """Run a call in a worker thread held on the FIFO; yield a dict that gets "result" once the FIFO is released."""
    @contextmanager
    def scan(fifo, call, *args):
        outcome = {}
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(call, *args)
            while True:
                try:
                    writer = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                    break
                except OSError as exc:
                    if exc.errno != errno.ENXIO:
                        raise
                    assert not future.done(), "queue scan finished without reading the FIFO"
            try:
                yield outcome
            finally:
                os.write(writer, b"{}")
                os.close(writer)
            outcome["result"] = future.result()
    return scan


@pytest.fixture
def lock_free():
    """Probe the queue's .lock with a non-blocking exclusive flock; True when it could be taken."""
    def probe(q):
        fd = os.open(q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except BlockingIOError:
                acquired = False
        finally:
            os.close(fd)
        return acquired
    return probe
