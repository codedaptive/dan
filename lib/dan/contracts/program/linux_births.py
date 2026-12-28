import os
import subprocess
import sys
from pathlib import Path

import pytest

from dan.adapters.proc import ProcAdapter


@pytest.fixture
def linux_births():
    if sys.platform != "linux":
        pytest.skip("Linux procfs contract")
    with subprocess.Popen(["/bin/cat"], stdin=subprocess.PIPE) as child:
        try:
            btime = int(next(line.split()[1] for line in Path("/proc/stat").read_text().splitlines()
                             if line.startswith("btime ")))
            hz = os.sysconf("SC_CLK_TCK")
            expected = {}
            for pid in (os.getpid(), child.pid):
                ticks = int(Path(f"/proc/{pid}/stat").read_text().rpartition(") ")[2].split()[19])
                seconds, micros = btime + ticks // hz, (ticks % hz) * 1_000_000 // hz
                expected[pid] = f"{seconds}.{micros:06d}"
            yield ProcAdapter(), expected
        finally:
            child.stdin.close()
