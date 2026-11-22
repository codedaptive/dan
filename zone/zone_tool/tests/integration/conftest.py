"""Setup for zone-tool's integration tests."""
import pytest


@pytest.fixture
def fake_clock_cli(tmp_path):
    """A CLI launcher with an advancing clock and an optional busy-job release."""
    shim = tmp_path / "clock_cli.py"
    shim.write_text('''\
import atexit
import json
import runpy
import sys
import time
from pathlib import Path

tool, beat_path, elapsed_path, busy_path, beat_offset, release_at = sys.argv[1:7]
sys.argv = [tool, *sys.argv[7:]]
start = time.time()
now = [start]
busy = Path(busy_path)
Path(beat_path).write_text(json.dumps({"beat": start - float(beat_offset)}))

def sleep(seconds):
    now[0] += seconds
    if release_at and now[0] - start >= float(release_at):
        job = json.loads(busy.read_text())
        if job["state"] == "running":
            job["state"] = "done"
            busy.write_text(json.dumps(job))

time.time = lambda: now[0]
time.sleep = sleep
atexit.register(lambda: Path(elapsed_path).write_text(str(now[0] - start)))
runpy.run_path(tool, run_name="__main__")
''')
    return shim
