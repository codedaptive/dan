# codechi:test zit
import json
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

from dan.paths.env_name import env_name


ROOT = Path(__file__).resolve().parents[4]


@contextmanager
def _running_runner(tmp_path, unwritable=False):
    queue = tmp_path / "queue"
    queue.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    load = tmp_path / "load"
    load.write_text("idle 0.0")
    log = tmp_path / "buildq-runner.log"
    if unwritable:
        log.mkdir()
        (temp / "codeteam-buildq-runner.log").mkdir()
    env = {
        "HOME": str(tmp_path), "TMPDIR": str(temp), env_name("CODETEAM_HOME"): str(tmp_path),
        env_name("CODETEAM_QUEUE_DIR"): str(queue), env_name("CODETEAM_BUILDQ_LOAD_FILE"): str(load),
        "PYTHONNOUSERSITE": "1", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    child = subprocess.Popen(["/bin/sleep", "60"])
    proc = None
    try:
        job = {"ticket": "job", "team": "team-test", "state": "running", "kind": "run",
               "class": "dev", "key": "k-job", "command": [], "submitted": time.time(),
               "started": time.time(), "cost": 1, "tool": "unused", "record": None,
               "env": {}, "worktree": str(tmp_path), "pid": child.pid}
        (queue / "job.json").write_text(json.dumps(job))
        proc = subprocess.Popen([sys.executable, str(ROOT / "bin/codeteam-buildq")], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 20
        heartbeat = tmp_path / "queue-runner.json"
        while time.monotonic() < deadline:
            if heartbeat.exists() and json.loads(heartbeat.read_text()).get("used") == 1:
                if unwritable or (log.exists() and "start argv=" in log.read_text()):
                    break
            if proc.poll() is not None:
                pytest.fail(f"runner exited before startup: {proc.returncode}; {proc.stderr.read()}")
            time.sleep(0.05)
        else:
            pytest.fail("runner did not start with the running job")
        yield proc, env, log
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=10)
            proc.stderr.close()
        if child.poll() is None:
            child.kill()
        child.wait(timeout=10)


@pytest.mark.parametrize("sig,code,message,unwritable", [
    pytest.param(signal.SIGTERM, 143, "exit: signal 15 SIGTERM, sender unknown", False, id="sigterm"),
    pytest.param(signal.SIGHUP, 129, "exit: signal 1 SIGHUP, sender unknown", False, id="sighup"),
    pytest.param(signal.SIGINT, 130, "exit: signal 2 SIGINT, sender unknown", False, id="sigint"),
    pytest.param(signal.SIGTERM, 143, None, True, id="log-unwritable"),
])
def test_runner_signal_exit(tmp_path, sig, code, message, unwritable):
    with _running_runner(tmp_path, unwritable) as (proc, _, log):
        proc.send_signal(sig)
        assert proc.wait(timeout=20) == code
        if unwritable:
            assert "Traceback" not in proc.stderr.read()
        else:
            last = log.read_text().splitlines()[-1]
            assert message in last
            assert f"ppid={os.getpid()}" in last


@pytest.mark.parametrize("sig, code, message", [
    pytest.param(signal.SIGTERM, 143, "exit: signal 15 SIGTERM, sender unknown", id="standby-sigterm"),
    pytest.param(signal.SIGHUP, 129, "exit: signal 1 SIGHUP, sender unknown", id="standby-sighup"),
    pytest.param(signal.SIGINT, 130, "exit: signal 2 SIGINT, sender unknown", id="standby-sigint"),
])
def test_standby_signal_exit(tmp_path, sig, code, message):
    with _running_runner(tmp_path) as (_, env, log):
        proc = subprocess.Popen([sys.executable, str(ROOT / "bin/codeteam-buildq"), "--standby"], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if ".runner.lock" in subprocess.run(
                    ["lsof", "-p", str(proc.pid)], capture_output=True, text=True, check=False
                ).stdout:
                    break
                if proc.poll() is not None:
                    pytest.fail(f"standby runner exited before waiting: {proc.returncode}; {proc.stderr.read()}")
                time.sleep(0.05)
            else:
                pytest.fail("standby runner did not open the runner lock")
            proc.send_signal(sig)
            assert proc.wait(timeout=20) == code
            last = log.read_text().splitlines()[-1]
            assert message in last
            assert f"ppid={os.getpid()}" in last
            if sig == signal.SIGINT:
                assert "Traceback" not in proc.stderr.read()
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=10)
            proc.stderr.close()


def test_standby_pending_signal_exit(tmp_path):
    with _running_runner(tmp_path) as (holder, env, log):
        old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
        try:
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "bin/codeteam-buildq"), "--standby", "--once"],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
            )
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if ".runner.lock" in subprocess.run(
                    ["lsof", "-p", str(proc.pid)], capture_output=True, text=True, check=False
                ).stdout:
                    break
                if proc.poll() is not None:
                    pytest.fail(f"standby runner exited before waiting: {proc.returncode}; {proc.stderr.read()}")
                time.sleep(0.05)
            else:
                pytest.fail("standby runner did not open the runner lock")
            proc.send_signal(signal.SIGTERM)
            holder.kill()
            holder.wait(timeout=10)
            assert proc.wait(timeout=20) == 143
            lines = log.read_text().splitlines()
            assert "exit 0: once" in lines[-1]
            assert all("exit: signal" not in line for line in lines)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=10)
            proc.stderr.close()


@pytest.mark.parametrize("argv, extra_env, reason", [
    pytest.param(["--once"], {}, "once", id="once"),
    pytest.param([], {env_name("CODETEAM_BUILDQ_IDLE_EXIT"): "1", env_name("CODETEAM_BUILDQ_TICK"): "0.1"}, "idle", id="idle"),
])
def test_runner_clean_exit(tmp_path, argv, extra_env, reason):
    queue = tmp_path / "queue"
    queue.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    load = tmp_path / "load"
    load.write_text("idle 0.0")
    env = {
        "HOME": str(tmp_path), "TMPDIR": str(temp), env_name("CODETEAM_HOME"): str(tmp_path),
        env_name("CODETEAM_QUEUE_DIR"): str(queue), env_name("CODETEAM_BUILDQ_LOAD_FILE"): str(load),
        "PYTHONNOUSERSITE": "1", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", **extra_env,
    }
    result = subprocess.run([sys.executable, str(ROOT / "bin/codeteam-buildq"), *argv], env=env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0
    assert f"exit 0: {reason}" in (tmp_path / "buildq-runner.log").read_text().splitlines()[-1]


def test_runner_startup_error_logs_and_exits(tmp_path):
    queue = tmp_path / "queue"
    queue.write_text("")
    temp = tmp_path / "temp"
    temp.mkdir()
    env = {
        "HOME": str(tmp_path), "TMPDIR": str(temp), env_name("CODETEAM_HOME"): str(tmp_path),
        env_name("CODETEAM_QUEUE_DIR"): str(queue), "PYTHONNOUSERSITE": "1", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    result = subprocess.run([sys.executable, str(ROOT / "bin/codeteam-buildq")], env=env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 1
    assert "FileError" in result.stderr
    log = tmp_path / "buildq-runner.log"
    assert log.exists()
    assert any("exit: FileError: [Errno 17] File exists: " in line and queue.name in line
               for line in log.read_text().splitlines())


def test_runner_lock_held_exit(tmp_path):
    with _running_runner(tmp_path) as (proc, env, log):
        try:
            result = subprocess.run([sys.executable, str(ROOT / "bin/codeteam-buildq")], env=env,
                                    capture_output=True, text=True, timeout=20)
            assert result.returncode == 0
            assert any("exit 0: runner lock held by another runner" in line
                       for line in log.read_text().splitlines())
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=20)
