#!/opt/homebrew/bin/python3 -u
"""Queue waits and run times in job output and landing records."""
import contextlib
import importlib.machinery
import importlib.util
import io
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
sys.dont_write_bytecode = True


def load(name, path, quiet=False):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    if quiet:
        with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
            loader.exec_module(module)
    else:
        loader.exec_module(module)
    return module


cl = load("cl_queued", ROOT / "bin" / "codeteam-land", quiet=True)
zt = load("zt_queued", ROOT / "bin" / "zone-tool")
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


@pytest.mark.parametrize("results,expected", [
    pytest.param([{"name": "zone", "outcome": "PASS", "seconds": 614.04, "queued": 612},
                  {"name": "v2", "outcome": "PASS", "seconds": 3.0}],
                 [{"step": "zone", "result": "pass", "seconds": 614.0, "queued": 612},
                  {"step": "v2", "result": "pass", "seconds": 3.0}], id="queued"),
    pytest.param([{"name": "job", "outcome": "PASS", "seconds": 20.0, "queued": 12, "ran": 7},
                  {"name": "cached", "outcome": "PASS", "seconds": 3.0, "ran": 0},
                  {"name": "plain", "outcome": "PASS", "seconds": 2.0}],
                 [{"step": "job", "result": "pass", "seconds": 20.0, "queued": 12, "ran": 7},
                  {"step": "cached", "result": "pass", "seconds": 3.0, "ran": 0},
                  {"step": "plain", "result": "pass", "seconds": 2.0}], id="ran"),
])
def test_stage2_record(results, expected):
    assert cl.stage2_record(results) == expected


@pytest.mark.parametrize("results,expected", [
    pytest.param([{"name": "zone", "outcome": "PASS", "seconds": 614.04, "queued": 612},
                  {"name": "v2", "outcome": "PASS", "seconds": 3.0}],
                 [{"name": "zone", "result": "pass", "seconds": 614.0, "queued": 612},
                  {"name": "v2", "result": "pass", "seconds": 3.0}], id="queued"),
    pytest.param([{"name": "job", "outcome": "PASS", "seconds": 20.0, "queued": 12, "ran": 7},
                  {"name": "cached", "outcome": "PASS", "seconds": 3.0, "ran": 0},
                  {"name": "plain", "outcome": "PASS", "seconds": 2.0}],
                 [{"name": "job", "result": "pass", "seconds": 20.0, "queued": 12, "ran": 7},
                  {"name": "cached", "result": "pass", "seconds": 3.0, "ran": 0},
                  {"name": "plain", "result": "pass", "seconds": 2.0}], id="ran"),
])
def test_integration_result(results, expected):
    row = {"M": "m", "wo": "w", "overlapping": [], "zones": ["cli"]}
    assert cl.integration_result(row, results, "now")["tests"] == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
