"""The runner tests' setup: bin/ and share/ on sys.path, buildq and slot fixtures loading fresh modules,
and the held fixture (probes the runner lock)."""
import fcntl
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

import pytest

BIN = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BIN.parent / "share"))
sys.path.insert(0, str(BIN))


@pytest.fixture
def install_tmp_path():
    with tempfile.TemporaryDirectory(dir="/tmp") as path:
        yield Path(path)


@pytest.fixture
def fake_launchctl():
    with patch.dict(sys.modules):
        return runpy.run_path(str(BIN / "buildq" / "watchdog" / "tests" / "conftest.py"))["FakeLaunchctl"]


@pytest.fixture
def buildq(monkeypatch):
    """bin/codeteam-buildq as a fresh module registered in sys.modules as codeteam_buildq, restored when the test
    ends."""
    monkeypatch.setitem(sys.modules, "codeteam_buildq", None)
    loader = importlib.machinery.SourceFileLoader("codeteam_buildq", str(BIN / "codeteam-buildq"))
    module = sys.modules["codeteam_buildq"] = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("codeteam_buildq", loader))
    loader.exec_module(module)
    return module


@pytest.fixture
def slot(monkeypatch):
    """Load bin/codeteam-slot as a fresh module for each test."""
    monkeypatch.setitem(sys.modules, "codeteam_slot", None)
    loader = importlib.machinery.SourceFileLoader("codeteam_slot", str(BIN / "codeteam-slot"))
    module = sys.modules["codeteam_slot"] = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("codeteam_slot", loader))
    loader.exec_module(module)
    return module


def _held(q: Path) -> bool:
    """Whether some open file description holds Q/.runner.lock, probed as zone-tool's runner_held does."""
    fd = os.open(q / ".runner.lock", os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False


@pytest.fixture
def held():
    return _held
