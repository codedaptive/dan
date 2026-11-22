"""Setup for zone-tool's integration tests."""
import pytest


@pytest.fixture
def fake_clock_cli(tmp_path):
    """A CLI launcher with an advancing clock, an optional busy-job release and an optional late runner beat."""
    shim = tmp_path / "clock_cli.py"
    shim.write_text('''\
import atexit
import json
import runpy
import sys
import time
from pathlib import Path

tool, beat_path, elapsed_path, busy_path, beat_offset, release_at, beat_at = sys.argv[1:8]
sys.argv = [tool, *sys.argv[8:]]
start = time.time()
now = [start]
busy = Path(busy_path)
beat = Path(beat_path)
if not beat_at:
    beat.write_text(json.dumps({"beat": start - float(beat_offset)}))

def sleep(seconds):
    global beat_at
    now[0] += seconds
    if beat_at and now[0] - start >= float(beat_at):
        beat.write_text(json.dumps({"beat": now[0]}))
        beat_at = ""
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
