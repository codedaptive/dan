import os
import re
import time

import pytest


@pytest.mark.parametrize("scheme, output", [("FakeScheme", "Compiling FakeTarget")])
def test_slot_xcodebuild_silence(fake_xcodebuild, run_slot, scheme, output):
    returncode, stdout, stderr = run_slot(scheme)
    assert returncode == 124
    assert output in stdout
    failed = [line for line in stderr.splitlines() if line.startswith("FAILED:")]
    assert len(failed) == 1
    assert failed[0].startswith(f"FAILED: {scheme}: ")
    assert re.search(r"printed nothing for \d+\.\d min \(hung: ", failed[0])
    assert f"last output: {output}" in failed[0]
    pid = int((fake_xcodebuild / "pid").read_text())
    # the slot kills a silent tool within its silence limit plus its kill grace (about 10 s)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    pytest.fail(f"fake xcodebuild pid {pid} still alive 30 s after the slot returned")
