"""The one setup of the build queue's tests in zone/tests (test_buildq_*.py, test_flow_two.py) and its integration
scripts (disk-and-gate.py, queue-sweeper.py, slot-same-build.py), loaded with runpy.run_path: load() reads one of
bin's scripts as a module, the buildq fixture loads bin/codeteam-buildq fresh for each test, and held() probes the
runner lock. Not a test file by name, so neither pytest nor zone-tool runs it."""
import fcntl
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]


def load(script, name):
    """bin/<script> as a fresh module registered in sys.modules as `name` (its dataclasses look themselves up there)."""
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / script))
    module = sys.modules[name] = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


@pytest.fixture
def buildq(monkeypatch):
    monkeypatch.setitem(sys.modules, "codeteam_buildq", None)        # restored when the test ends
    return load("codeteam-buildq", "codeteam_buildq")


def held(q: Path) -> bool:
    """Whether some open file description holds Q/.runner.lock, probed as zone-tool's runner_held does."""
    fd = os.open(q / ".runner.lock", os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False
