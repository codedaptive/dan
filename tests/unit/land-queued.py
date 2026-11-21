#!/opt/homebrew/bin/python3 -u
"""Queue waits and run times in job output. Their landing records are tests/unit/land-stage2-group.py's stage2_record
and integration_result tables."""
import contextlib
import importlib
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
sys.dont_write_bytecode = True
setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_queued")
zt = setup.load_entry("zt_queued", ROOT / "bin" / "zone-tool", run=None)
NO_QUEUE = Path("/nonexistent/queue")
SUMMARY = "zone-test: PASS (exit 0); record /t/.test-record.json"


@pytest.mark.parametrize("job,expected", [
    pytest.param({"ticket": "20261113-180437-ea3aee", "submitted": 100.0, "started": 400.4,
                  "finished": 402.0, "exit": 0, "result": "PASS", "record": "/t/.test-record.json"},
                 ["zone-tool: queued 300 s, ran 2 s (job 20261113-180437-ea3aee)", SUMMARY], id="ran"),
    pytest.param({"ticket": "t1", "submitted": 1.0, "started": 1.0, "finished": 1.0, "exit": 0,
                  "result": "PASS", "answered": True, "record": "/t/.test-record.json"}, None, id="answered"),
    pytest.param({"ticket": "t2", "submitted": 1.0, "started": None, "finished": 5.0, "exit": 0,
                  "result": "PASS", "record": "/t/.test-record.json"}, None, id="no-start"),
])
def test_print_done(job, expected):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        zt.print_done(NO_QUEUE, job)
    lines = out.getvalue().splitlines()
    if expected is None:
        assert not any(line.startswith("zone-tool: queued") for line in lines)
    else:
        assert lines[-2:] == expected


@pytest.mark.parametrize("text,expected", [
    pytest.param(f"log line\nzone-tool: queued 612 s, ran 2 s (job 20261113-180437-ea3aee)\n{SUMMARY}\n", 612, id="one"),
    pytest.param(f"zone-tool: queued 10 s, ran 5 s (job a)\n{SUMMARY}\n"
                 f"zone-tool: queued 7 s, ran 1 s (job b)\n{SUMMARY}\n", 17, id="two"),
    pytest.param("zone-tool: queued 99 s, ran 1 s (job x)\nmore output\n", None, id="not-before-summary"),
    pytest.param(f"{SUMMARY}\n", None, id="no-wait"),
])
def test_queued_seconds(text, expected):
    assert cl.queued_seconds(text) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
