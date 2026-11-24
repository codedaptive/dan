"""Setup for zone-tool's integration tests.

Past 150 lines: this is the folder's one shared setup file (small-files rule 4), so every fixture here lives together.
"""
import errno
import fcntl
import json
import os
import select
import subprocess
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace

import pytest


@pytest.fixture
def target_check_repo(cli_repo, tmp_path, root):
    """A scratch repo with crate `crates/x`, a stub `cargo` (its directory first on PATH) and a stub native check
    command, each logging its arguments; returns (repo, env, cargo_log, native_log, native)."""
    repo, env, _, git = cli_repo
    (repo / "crates/x").mkdir(parents=True)
    (repo / "crates/x/Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
    git("add", "crates/x/Cargo.toml")
    git("commit", "-qm", "add crate")
    cargo_log = tmp_path / "cargo.log"
    cargo_log.write_text("")
    cargo = tmp_path / "cargo"
    cargo.write_text('#!/bin/sh\npwd >> "$CARGO_CWD"\nprintf "%s\\n" "$@" >> "$CARGO_LOG"\n')
    cargo.chmod(0o755)
    native_log = tmp_path / "native.log"
    native_log.write_text("")
    native = tmp_path / "native"
    native.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$NATIVE_LOG"\n')
    native.chmod(0o755)
    env.pop("TARGET", None)
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"),
               CODETEAM_HOME=str(root), CODETEAM_SLOT_HELD="1", PATH=f"{tmp_path}{os.pathsep}{env['PATH']}",
               CARGO_LOG=str(cargo_log), CARGO_CWD=str(tmp_path / "cargo-cwd"), NATIVE_LOG=str(native_log))
    return repo, env, cargo_log, native_log, native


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
def held_same_tree_job(cli_repo, root, tmp_path):
    """Submit real same-tree jobs whose test signals a ready FIFO and holds until released; kill any left running."""
    repo, env, _, _ = cli_repo
    ready, release = tmp_path / "ready", tmp_path / "release"
    os.mkfifo(ready)
    os.mkfifo(release)
    command = ["sh", "-c", 'printf "ready\\n" > "$1"; read -r line < "$2"', "sh", str(ready), str(release)]
    base = [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "30",
            "--key", "cached-wait-fallback"]
    ready_fd = os.open(ready, os.O_RDONLY | os.O_NONBLOCK)
    processes = []

    def submit(*extra):
        processes.append(subprocess.Popen([*base, *extra, "--", *command], cwd=repo, env=env,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        return processes[-1]

    def wait_ready():
        assert select.select([ready_fd], [], [], 30)[0], "first job did not start its test"
        assert os.read(ready_fd, 100) == b"ready\n"

    def go():
        with release.open("w") as fifo:
            fifo.write("go\n")

    try:
        yield SimpleNamespace(submit=submit, wait_ready=wait_ready, release=go)
    finally:
        os.close(ready_fd)
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.wait()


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
