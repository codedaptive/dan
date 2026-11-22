"""Real own-wrapper spawn/exec, status/stdio, signals, timeout and refusal boundaries."""

import os
import shlex
import signal
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("absolute", [False, True], ids=["relative", "absolute"])
def test_status_stdin_stdout_and_stderr_pass_through(own_processes, absolute):
    r = own_processes.harness(
        own_processes.stub,
        str(own_processes.stub) if absolute else "ssh",
        "stdio",
        input="in\n",
        text=True,
        env=own_processes.env,
    )
    assert (r.returncode, r.stdout, r.stderr) == (7, "in\n", "err\n")


def test_a_command_that_cannot_start_is_exit_127_with_its_name(own_processes):
    r = own_processes.harness("/no/such/dir/ssh", "ssh", text=True, env=own_processes.env)
    assert r.returncode == 127 and "/no/such/dir/ssh" in r.stderr


def test_a_non_approved_missing_ssh_path_is_refused(own_processes):
    r = subprocess.run([own_processes.own, "/no/such/dir/ssh"], capture_output=True, text=True, env=own_processes.env)
    assert r.returncode == 2 and "/no/such/dir/ssh" in r.stderr


def test_term_is_passed_on_to_the_command(own_processes):
    p = subprocess.Popen(
        [sys.executable, "-c", own_processes.script, str(own_processes.stub), "ssh", "term"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=own_processes.env,
    )
    try:
        assert p.stdout.readline() == "ready\n"
        p.send_signal(signal.SIGTERM)
        assert p.wait(timeout=10) == 3
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=10)
        p.stdout.close()
        p.stderr.close()


def test_a_time_limit_inside_it_ends_the_command_with_exit_124(own_processes):
    r = own_processes.harness(own_processes.stub, "/usr/bin/timeout", "1", "ssh", "timeout", env=own_processes.env)
    assert r.returncode == 124


@pytest.mark.parametrize(
    "argv, name",
    [
        (["/bin/sh", "-c", "TOUCH"], "/bin/sh"),
        (["/usr/bin/timeout", "5", "/bin/sh", "-c", "TOUCH"], "/bin/sh"),
        (["/usr/bin/timeout"], "/usr/bin/timeout"),
    ],
)
def test_a_refused_command_is_never_started(own_processes, argv, name):
    marker = own_processes.root / "marker"
    argv = [f"touch {shlex.quote(str(marker))}" if a == "TOUCH" else a for a in argv]
    r = subprocess.run([own_processes.own, *argv], capture_output=True, text=True, env=own_processes.env)
    assert r.returncode == 2 and name in r.stderr and (not marker.exists())
