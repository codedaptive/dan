"""watch-agent reports helper states and exit codes from real transcript files."""

import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


@pytest.mark.parametrize("case,code,tokens,extra", [
    ("handback", 0, (), ()),
    ("finished", 3, ("parent123", "finished"), ()),
    ("ticket", 4, ("blocked", "2026-01-01T00:00:01.000Z", "20261202-150344-abcdef"), ()),
    ("quiet", 4, ("quiet",), ()),
    ("retry", 4, ("retry wait",), ()),
    ("quiet", 2, (), ("--stall", "12")),
], ids=["handback", "dead-finished", "blocked-ticket", "quiet-old", "retry-wait", "stall-rejected"])
def test_watch_agent(watch_transcript, tmp_path, case, code, tokens, extra):
    path = watch_transcript.build(case)
    # Every transcript a day old and no build process anywhere: only a record of its end may make it dead.
    old = time.time() - 86400
    os.utime(path, (old, old))
    env = {**os.environ, "HOME": str(tmp_path), "CODETEAM_HOME": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"}
    script = Path(__file__).resolve().parents[3] / "bin/watch-agent"
    run = subprocess.run([sys.executable, str(script), "parent123", "--max", "0", "--interval", "1", *extra],
                         env=env, capture_output=True, text=True)
    assert run.returncode == code, run.stdout + run.stderr
    if tokens:
        assert any(all(token in line for token in tokens) for line in run.stdout.splitlines()), run.stdout
