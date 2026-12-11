"""The operating system's birth token for a real child process."""
import importlib
import os
import re
import subprocess
import time

import pytest

from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize("state", ["running", "exited"])
def test_process_birth(state):
    process_birth = importlib.import_module("codeteam2.herdr.process_birth").process_birth
    t0 = time.time()
    child = subprocess.Popen(["cat"], stdin=subprocess.PIPE)
    t1 = time.time()
    try:
        birth = process_birth(child.pid)
        assert birth is not None
        assert re.fullmatch(r"\d+\.\d{6}", birth)
        # Allow 10 ms for granularity between the wall clock and the kernel's start timestamp.
        assert t0 - 0.01 <= float(birth) <= t1 + 0.01
        assert birth != process_birth(os.getpid())
    finally:
        child.stdin.close()
        child.wait()
    if state == "exited":
        assert process_birth(child.pid) is None
