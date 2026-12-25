# codechi:test zit
import fcntl
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.mark.parametrize("case,code", [
    pytest.param("deadline", 4, id="deadline-withdraws"),
    pytest.param("queue-full-deadline", 4, id="queue-full-deadline"),
    pytest.param("never-alive", 7, id="admission-fault-withdraws"),
    pytest.param("never-alive-past-deadline", 7, id="never-alive-past-deadline"),
    pytest.param("quiet-past-deadline", 7, id="quiet-past-deadline"),
    pytest.param("missing-absolute", 2, id="missing-absolute-no-job"),
    pytest.param("absolute-wrapper", 2, id="absolute-wrapper-no-job"),
    pytest.param("bare-wrapper", 2, id="bare-wrapper-no-job"),
    pytest.param("deadline-race", 4, id="deadline-grant-race"),
    pytest.param("deadline-race-read-only", 4, id="deadline-grant-lock-create-fails"),
    pytest.param("deadline-race-lock-stuck", 4, id="deadline-grant-lock-stuck"),
])
def test_always_command_refuses(ports, world, tmp_path, capsys, case, code):
    from dan.buildq.slot.always_command import always_command
    from dan.buildq.slot.always_refused import AlwaysRefused

    tool = tmp_path / "tools" / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "codeteam-slot" if case in ("absolute-wrapper", "bare-wrapper") else "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    if case in ("deadline", "deadline-race", "deadline-race-read-only", "deadline-race-lock-stuck",
                "quiet-past-deadline", "queue-full-deadline"):
        world.files.lock(world.q / ".runner.lock")
        world.write(world.beat, {"beat": ports.clock.now()})
        if case == "quiet-past-deadline":
            ports.env[env_name("CODETEAM_BUILDQ_STALE")] = ".25"
    elif case in ("never-alive", "never-alive-past-deadline"):
        ports.env.update({env_name("CODETEAM_BUILDQ_LAUNCH"): "dead",
                          env_name("CODETEAM_BUILDQ_START_WAIT"): ".3"})
        ports.proc.programs["dead"] = lambda call: (0, Result(0))
    if case == "queue-full-deadline":
        def queue_full():
            path, = world.files.glob(world.q, "*.json")
            world.write(path, world.read(path.stem) | {"position": 3})

        ports.clock.call_later(.1, queue_full)
    granted = []
    granted_rows = []
    start = ports.clock.now()
    if case in ("deadline-race", "deadline-race-read-only", "deadline-race-lock-stuck"):
        locks = []
        ports.clock.call_later(.1, lambda: locks.append(world.files.lock(world.q / ".lock")))
        if case == "deadline-race-lock-stuck":
            ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "1"
            ports.clock.call_later(10, lambda: world.files.unlock(locks.pop()))

        def grant():
            path, = world.files.glob(world.q, "*.json")
            row = world.read(path.stem)
            assert ports.clock.now() > row["submitted"] + .2
            row = row | {"state": "running", "started": ports.clock.now()}
            world.write(path, row)
            granted.append(path)
            granted_rows.append(row)
            if case != "deadline-race-lock-stuck":
                world.files.unlock(locks.pop())
            if case == "deadline-race-read-only":
                ports.files.remove(world.q / ".lock")
                ports.files.read_only.add(world.q)

        ports.clock.call_later(.25, grant)
    name = str(tmp_path / "missing-tool") if case == "missing-absolute" else str(tool) if case == "absolute-wrapper" else "custom-tool"
    with pytest.raises(AlwaysRefused) as refused:
        deadline = .23 if case == "quiet-past-deadline" else .2 if case in (
            "deadline", "deadline-race", "deadline-race-read-only", "deadline-race-lock-stuck",
            "never-alive-past-deadline", "queue-full-deadline") else None
        always_command(ports, deadline, [name, "arg"])
    assert refused.value.code == code
    if case == "never-alive":
        assert "ARGV did not start" in str(refused.value)
    if case == "queue-full-deadline":
        assert capsys.readouterr().err == ""
    jobs = world.files.glob(world.q, "*.json")
    assert len(jobs) == (0 if case in ("missing-absolute", "absolute-wrapper", "bare-wrapper") else 1)
    if case in ("deadline-race", "deadline-race-read-only", "deadline-race-lock-stuck"):
        assert granted == jobs
        assert world.read(jobs[0].stem)["state"] == ("broken" if case == "deadline-race" else "running")
        if case == "deadline-race-lock-stuck":
            assert world.read(jobs[0].stem) == granted_rows[0]
            assert ports.clock.now() - start < 2
    else:
        assert all(world.read(path.stem)["state"] == "broken" for path in jobs)


@pytest.mark.parametrize("args,code", [
    pytest.param(["--always", "--", "cargo", "build"], 2, id="refused-gated-name"),
    pytest.param(["--always", "cargo"], 2, id="parse-fault"),
    pytest.param(["--always", "--", "/usr/bin/true"], 7, id="queue-fault"),
])
def test_always_entry_refuses(tmp_path, args, code):
    root = Path(__file__).resolve().parents[4]
    if code == 7:
        (tmp_path / "queue").write_text("not a queue")
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(root / "lib"), env_name("CODETEAM_QUEUE_DIR"): str(tmp_path / "queue")}
    result = subprocess.run([sys.executable, str(root / "bin/codeteam-slot"), *args],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=10)
    assert result.returncode == code
    assert len(result.stderr.splitlines()) == 1
    assert result.stderr.startswith("ccdan slot: ")
    if code == 7:
        assert "ARGV did not start" in result.stderr


def test_gated_entry_no_fallback_on_queue_fault(tmp_path):
    root = Path(__file__).resolve().parents[4]
    marker = tmp_path / "ran"
    cargo = tmp_path / "cargo"
    cargo.write_text('#!/bin/sh\n: > "$MARKER"\n')
    cargo.chmod(0o700)
    (tmp_path / "blocked").write_text("not a queue")
    env = {"HOME": str(tmp_path), "PATH": f"{tmp_path}:/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(root / "lib"), "MARKER": str(marker),
           env_name("CODETEAM_QUEUE_DIR"): str(tmp_path / "blocked/queue"),
           env_name("CODETEAM_SLOT_NO_FALLBACK"): "1"}
    result = subprocess.run([sys.executable, str(root / "bin/codeteam-slot"), "cargo", "build"],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=10)
    assert result.returncode == 7
    assert len(result.stderr.splitlines()) == 1 and result.stderr.startswith("ccdan slot: ")
    assert not marker.exists()


@pytest.mark.parametrize("deadline,code,late_grant", [
    pytest.param("0.5", 4, False, id="deadline"),
    pytest.param("0.5", 4, True, id="late-grant"),
])
def test_always_entry_deadline_refuses(tmp_path, deadline, code, late_grant):
    root = Path(__file__).resolve().parents[4]
    queue = tmp_path / "queue"
    queue.mkdir()
    (tmp_path / "queue-runner.json").write_text(json.dumps({"beat": time.time()}))
    marker = tmp_path / "ran"
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(root / "lib"), env_name("CODETEAM_QUEUE_DIR"): str(queue),
           env_name("CODETEAM_BUILDQ_TICK"): ".05", env_name("CODETEAM_BUILDQ_STALE"): "3600"}
    stopped = threading.Event()
    granted = threading.Event()

    def grant():
        while not stopped.wait(.05):
            with (queue / ".lock").open("a") as queue_lock:
                fcntl.flock(queue_lock, fcntl.LOCK_EX)
                jobs = list(queue.glob("*.json"))
                if jobs:
                    job = jobs[0]
                    row = json.loads(job.read_text())
                    if row["state"] != "queued":
                        return
                    row.update(state="running", started=row["submitted"] + 10)
                    replacement = queue / ".grant.json.tmp"
                    replacement.write_text(json.dumps(row))
                    os.replace(replacement, job)
                    granted.set()
                    return

    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        thread = threading.Thread(target=grant) if late_grant else None
        if thread:
            thread.start()
        try:
            result = subprocess.run([sys.executable, str(root / "bin/codeteam-slot"), "--always", "--deadline", deadline,
                                     "--", "/bin/sh", "-c", 'touch "$1"', "sh", str(marker)],
                                    cwd=tmp_path, env=env, capture_output=True, text=True, timeout=10)
        finally:
            stopped.set()
            if thread:
                thread.join()
    if late_grant:
        assert granted.is_set()
    assert result.returncode == code
    assert len(result.stderr.splitlines()) == 1
    assert result.stderr.startswith("ccdan slot: ")
    assert not marker.exists()
    job, = queue.glob("*.json")
    assert json.loads(job.read_text())["state"] == "broken"


@pytest.mark.parametrize("code", [
    pytest.param(2, id="child-exit-2"),
    pytest.param(4, id="child-exit-4"),
    pytest.param(7, id="child-exit-7"),
])
def test_always_entry_passes_child_exit(tmp_path, code):
    root = Path(__file__).resolve().parents[4]
    queue = tmp_path / "queue"
    queue.mkdir()
    (queue / "parent.json").write_text(json.dumps({"kind": "slot", "state": "running", "pid": os.getpid(),
                                                   "submitted": time.time()}))
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(root / "lib"), env_name("CODETEAM_QUEUE_DIR"): str(queue),
           env_name("CODETEAM_SLOT_TICKET"): "parent"}
    result = subprocess.run([sys.executable, str(root / "bin/codeteam-slot"), "--always", "--", "/bin/sh",
                             "-c", f"exit {code}"], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == code
    assert result.stderr == ""
    assert sorted(path.name for path in queue.glob("*.json")) == ["parent.json"]
