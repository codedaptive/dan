import contextlib
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest


@pytest.mark.parametrize("scheme, output", [("FakeScheme", "Compiling FakeTarget")])
def test_slot_xcodebuild_silence(fake_xcodebuild, scheme, output):
    env = os.environ.copy()
    env.update(PATH=f"{fake_xcodebuild}:/usr/bin:/bin", CODETEAM_SLOT_HELD="1", CODETEAM_XCODEBUILD_SILENCE="2")
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    env.pop("CODETEAM_HANG_CPU_PCT", None)
    slot = Path(__file__).resolve().parents[4] / "codeteam-slot"
    proc = subprocess.Popen(
        [sys.executable, str(slot), "xcodebuild", "-scheme", scheme, "build-for-testing"],
        env=env, start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        try:
            stdout, stderr = proc.communicate(timeout=60)
            returncode = proc.returncode
        except subprocess.TimeoutExpired:
            returncode = proc.returncode
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    assert returncode == 124
    assert output in stdout
    assert any(line.startswith(f"FAILED: {scheme}: ") and f"last output: {output}" in line
               for line in stderr.splitlines())
