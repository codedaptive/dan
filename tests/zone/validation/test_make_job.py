"""Check make exit codes and summaries with a disposable queue runner."""
import json
import os
import re
import subprocess
import sys
import time

from zone.conftest import run, scratch_env, write_tree

CASES = r"""
01|run|true|0|0|^zone-test: PASS \(exit 0\)|
04|never|true|1|4|WAITING: zone-tool job wait [0-9]{8}-[0-9]{6}-[0-9a-f]{6}$|
05|run|false|0|1|^zone-test: FAIL \(exit 1\)|
06|run|true||0|^zone-test: PASS \(exit 0\)|
07|run|true|0|8|^zone-test: SKIPPED \(no check at this level\)$|jin
08|run|exit 8|0|8|Error 8|inplace
"""
RUNNER = r"""import fcntl, json, os, subprocess, sys, time
from pathlib import Path

mode, q = sys.argv[1], Path(os.environ["CODETEAM_QUEUE_DIR"])
tick, idle_exit = float(os.environ.get("CODETEAM_BUILDQ_TICK", "1")), float(os.environ.get("CODETEAM_BUILDQ_IDLE_EXIT", "0"))
q.mkdir(parents=True, exist_ok=True)
lock, deadline = open(q / ".runner.lock", "a"), time.monotonic() + 0.5
while True:   # a client probe (brief LOCK_NB) may hold it for an instant: retry, as bin/codeteam-buildq does
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        break
    except BlockingIOError:
        if time.monotonic() >= deadline:
            sys.exit(0)
        time.sleep(0.02)


def write(path, obj):
    tmp = path.with_name("." + path.name + ".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def update(path, **changes):
    with open(q / ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        job = json.loads(path.read_text())
        job.update(changes)
        write(path, job)
    return job


running, last_busy = None, time.time()
while not (q.parent / "stop").exists():
    write(q.parent / "queue-runner.json", {"pid": os.getpid(), "beat": time.time(), "budget": 6, "used": 0,
                                           "swap": 0.0, "swap_max": 0.9, "swap_hold": False})
    pending = [p for p in sorted(q.glob("*.json")) if json.loads(p.read_text()).get("state") == "queued"]
    if mode == "run" and running is None and pending:
        job = update(pending[0], state="running", started=time.time(), pid=None)
        child = subprocess.Popen([job["tool"], "test", *job["test_flags"], "--", *job["command"]],
                                 cwd=job["worktree"], stdin=subprocess.DEVNULL, start_new_session=True,
                                 env=dict(job["env"], CODETEAM_SLOT_HELD="1", CODETEAM_BUILDQ_TICKET=job["ticket"]),
                                 stdout=open(q / (job["ticket"] + ".log"), "w"), stderr=subprocess.STDOUT)
        running = pending[0], child
        update(pending[0], pid=child.pid)
    elif mode == "run" and running is not None and running[1].poll() is not None:
        record = Path(json.loads(running[0].read_text())["record"])
        rec = json.loads(record.read_text()) if record.exists() else {}
        update(running[0], state="done", exit=rec.get("exit", running[1].returncode), result=rec.get("result"),
               finished=time.time(), pid=None)
        running = None
    if running is not None or pending or mode == "never":
        last_busy = time.time()
    elif idle_exit and time.time() - last_busy >= idle_exit:
        break
    time.sleep(tick)
"""


def test_make_queue_results(root, tmp_path):
    for row in CASES.strip().splitlines():
        number, mode, command, wait, want, summary, team = row.split("|")
        folder = tmp_path / number
        repo = write_tree(folder / "team-x/repo", {"pkg/a.txt": "a\n"})
        stub = write_tree(folder / "stub", {"tmutil": '#!/bin/sh\necho "$*" >> "$TMUTIL_LOG"\n'})
        (stub / "tmutil").chmod(0o700)
        queue = folder / "run/queue"
        queue.parent.mkdir()
        launcher = folder / "runner"
        launcher.write_text(f"#!{sys.executable}\nimport sys\nsys.argv.append({mode!r})\n" + RUNNER)
        launcher.chmod(0o700)
        env = scratch_env(folder)
        env.update(PATH=f"{stub}:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin", TMPDIR=str(folder),
                   MAKEFILES=os.environ.get("ZONE_MK") or str(root / "zone/zone.mk"),
                   CODETEAM_HOME=str(root), CODETEAM_ZONE="pkg", CODETEAM_QUEUE_DIR=str(queue),
                   CODETEAM_BUILDQ=str(launcher), CODETEAM_BUILDQ_TICK="0.05", CODETEAM_BUILDQ_STALE="60",
                   CODETEAM_BUILDQ_IDLE_EXIT="1", CODETEAM_BUILDQ_START_WAIT="10",
                   CODETEAM_BUILDQ_LAUNCH=str(root / "zone/tests/fake-launchctl"), TMUTIL_LOG=str(folder / "tmutil.log"))
        for args in (("init", "-q"), ("config", "maintenance.auto", "false"), ("config", "gc.auto", "0"),
                     ("add", "-A"), ("commit", "-qm", "initial")):
            run(["git", *args], repo, env, check=True)
        if team:
            env["CODETEAM_BUILDQ_TICKET"] = "in-place"
        if team == "jin":
            manifest = folder / "team.toml"
            manifest.write_text('[land]\nroot_files = ["jin.toml"]\n[[lanes]]\nname = "pkg"\npath = "pkg"\n'
                                'owns = ["pkg"]\n[lanes.jin_checks]\nzone = ["pkg-zone"]\n')
            env.update(CODETEAM_MANIFEST=str(manifest), CODETEAM_SESSION="pkg")
        child = None
        try:
            if mode == "never":
                child = subprocess.Popen([str(launcher)], env=env, cwd=repo)
                for _ in range(100):
                    if (queue.parent / "queue-runner.json").exists():
                        break
                    time.sleep(0.1)
                assert (queue.parent / "queue-runner.json").stat().st_size
            result = run(["/usr/bin/make", "--no-print-directory", "zone-test-one", "DIR=pkg",
                          "ZONE_TEST_ONE_CMD=" + command, *(["ZONE_JOB_WAIT=" + wait] if wait else [])], repo, env)
            output = result.stdout + result.stderr
            assert (result.returncode == 0) == (want == "0"), (number, output)
            assert want == "0" or "Error " + want in output, (number, output)
            assert re.search(summary, output, re.MULTILINE), (number, output)
            if team == "jin":
                assert output.count("zone-test: SKIPPED") == 1
                assert [line for line in output.splitlines() if "zone-test:" in line][-1] == "zone-test: SKIPPED (no check at this level)"
            else:
                assert "zone-test: SKIPPED" not in output
            if number == "01":
                job, = (json.loads(path.read_text()) for path in queue.glob("*.json"))
                assert (job["class"], job["state"]) == ("dev", "done")
        finally:
            (queue.parent / "stop").touch()
            if child is not None:
                child.wait()
