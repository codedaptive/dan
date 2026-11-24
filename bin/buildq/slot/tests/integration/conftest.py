import contextlib
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest


@pytest.fixture
def fake_xcodebuild(tmp_path):
    """An idle xcodebuild that records its PID and emits one line before sleeping."""
    tool = tmp_path / "xcodebuild"
    tool.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$$\" > '{tmp_path / 'pid'}'\nprintf 'Compiling FakeTarget\\n'\nexec sleep 300\n")
    tool.chmod(0o755)
    return tmp_path


@pytest.fixture
def run_slot(fake_xcodebuild):
    """Yields run(scheme): runs codeteam-slot on the fake xcodebuild with a 2 s silence limit and returns (returncode, stdout, stderr)."""
    env = os.environ.copy()
    env.update(PATH=f"{fake_xcodebuild}:/usr/bin:/bin", CODETEAM_SLOT_HELD="1", CODETEAM_XCODEBUILD_SILENCE="2")
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.pop("CODETEAM_HANG_CPU_PCT", None)
    slot = Path(__file__).resolve().parents[4] / "codeteam-slot"
    procs = []

    def run(scheme):
        proc = subprocess.Popen(
            [sys.executable, str(slot), "xcodebuild", "-scheme", scheme, "build-for-testing"],
            env=env, start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        procs.append(proc)
        try:
            stdout, stderr = proc.communicate(timeout=60)
            return proc.returncode, stdout, stderr
        except subprocess.TimeoutExpired:
            # Taken before the kill, so a hung slot reports None, not the kill's status.
            returncode = proc.returncode
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            return returncode, stdout, stderr

    yield run
    for proc in procs:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
