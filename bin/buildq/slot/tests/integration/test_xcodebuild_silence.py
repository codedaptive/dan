import os
import re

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
    # the slot TERMs a silent tool and waits for it (up to its kill grace) before it returns 124, so a tool that obeys TERM is already gone
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return
    pytest.fail(f"fake xcodebuild pid {pid} still alive after the slot returned")
