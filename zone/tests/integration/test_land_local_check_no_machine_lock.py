"""A local land check runs despite a held machine lock and leaves no ticket directory.

This is a ZIT because it uses a real child process, flock and temporary files (rule 11).
"""

import fcntl
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
LAND = ROOT / "bin" / "codeteam-land"

LAND_WAITER = r'''
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

land_path, share, root, name = sys.argv[1:]
sys.path.insert(0, share)
loader = importlib.machinery.SourceFileLoader("land_fifo_test", land_path)
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch("subprocess.run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(module)
module.HERE = Path(root) / "bin"
module.hang_settings = lambda team: {}
module.team_env = lambda team, group=None: {}
module.toolchain_cmd = lambda tier: ""
module.toolchain_fp = lambda tier: "fingerprint"
module.kinds_by_name = lambda env: False
def suite(*args, **kwargs):
    with (Path(root) / "order").open("a") as order:
        order.write(name + "\n")
    return SimpleNamespace(stdout='suite output\n{"hash":"abc","result":"pass"}\n', stderr="", returncode=0)
module.subprocess.run = suite
team = SimpleNamespace(zones={}, cfg={}, m={"env": {}})
result = module.run_land_check(team, {"local": True, "path": root, "suite": "test"}, "abc", "validation")
assert result == {"hash": "abc", "result": "pass"}, result
'''


@contextmanager
def plain_lock(lock):
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)


@pytest.fixture
def children():
    processes = []
    yield processes
    for process in processes:
        if process.poll() is None:
            process.kill()
        process.wait()


def start(children, script, *args):
    process = subprocess.Popen(
        [sys.executable, "-c", script, *(str(arg) for arg in args)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    children.append(process)
    return process


def finish(process):
    try:
        stdout, stderr = process.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise AssertionError("local land check waited on the machine lock") from None
    assert process.returncode == 0, f"child failed: stdout={stdout!r}, stderr={stderr!r}"


def test_local_land_check_takes_no_machine_lock(tmp_path, children):
    (tmp_path / "bin").mkdir()
    lock = tmp_path / "run" / "validation-local.lock"
    with plain_lock(lock):
        child = start(children, LAND_WAITER, LAND, ROOT / "share", tmp_path, "1")
        finish(child)
    assert (tmp_path / "order").read_text().splitlines() == ["1"]
    assert not (lock.parent / (lock.name + ".tickets")).exists()
