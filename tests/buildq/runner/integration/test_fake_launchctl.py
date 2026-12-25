# codechi:test zit
import os
import subprocess
import time
from pathlib import Path

import pytest

from dan.paths.env_name import env_name


@pytest.mark.parametrize("runner_exists,exit_code", [
    pytest.param(True, 0, id="starts-runner"),
    pytest.param(False, 113, id="missing-runner"),
])
def test_fake_launchctl(tmp_path, runner_exists, exit_code):
    root = Path(__file__).resolve().parents[4]
    runner = tmp_path / "runner"
    if runner_exists:
        runner.write_text('#!/bin/sh\nprintf "runner started\\n"\n')
        runner.chmod(0o755)
    env = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", env_name("CODETEAM_QUEUE_DIR"): str(tmp_path / "queue"),
           "CODETEAM_BUILDQ": str(runner)}
    result = subprocess.run([str(root / "zone/tests/fake-launchctl"), "kickstart",
                             f"gui/{os.getuid()}/com.codeteam.codeteam-buildq"],
                            env=env, capture_output=True, text=True, timeout=10)
    assert result.returncode == exit_code
    log = tmp_path / "buildq.log"
    if runner_exists:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if log.exists() and "runner started" in log.read_text():
                break
            time.sleep(0.05)
        assert log.exists() and "runner started" in log.read_text()
    else:
        assert result.stderr == f'Could not find service "com.codeteam.codeteam-buildq" in domain for user gui: {os.getuid()}\n'
        assert not log.exists()
