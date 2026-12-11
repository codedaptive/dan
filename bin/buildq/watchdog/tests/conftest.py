"""The one setup of the watchdog's tests in this folder (test_watchdog_*.py), loaded with runpy.run_path: the loader,
the watchdog modules the tests patch names in (each name where the module that calls it looks it up), the fakes of
launchctl and tmutil, and the patches that stand in for the parts of one watchdog pass. The integration/ folder's
conftest loads it the same way and uses its load_watchdog and module."""

import contextlib
import importlib
import importlib.machinery
import importlib.util
import io
import os
import sys
import tempfile
from pathlib import Path

import pytest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[3] / "codeteam-watchdog"


@pytest.fixture
def watchdog_install_tmp_path():
    with tempfile.TemporaryDirectory(dir="/tmp") as path:
        yield Path(path)


def unpatched_disk_free(path):
    raise AssertionError("tests patch free_gb.disk_free_gib")


disk_free = ModuleType("codeteam_disk_free")
disk_free.disk_free_gib = unpatched_disk_free
sys.modules["codeteam_disk_free"] = disk_free


def load_watchdog(name="watchdog_under_test"):
    """bin/codeteam-watchdog as a fresh module, with what its import printed; an import that runs a process or reads,
    writes or makes a file fails."""
    loader = importlib.machinery.SourceFileLoader(name, str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    output = io.StringIO()
    with (patch("sys.dont_write_bytecode", True),
          patch("subprocess.run", side_effect=AssertionError("subprocess during import")),
          patch("subprocess.Popen", side_effect=AssertionError("process during import")),
          patch("pathlib.Path.read_text", side_effect=AssertionError("state read during import")),
          patch("pathlib.Path.write_text", side_effect=AssertionError("state write during import")),
          patch("pathlib.Path.mkdir", side_effect=AssertionError("mkdir during import")),
          contextlib.redirect_stdout(output), contextlib.redirect_stderr(output)):
        loader.exec_module(module)
    return module, output.getvalue()


def module(name):
    """bin/buildq/watchdog/<name>.py as the entry imported it (load_watchdog first): the module whose lookups a test
    patches."""
    return importlib.import_module(f"buildq.watchdog.{name}")


def done(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeTmutil:
    """tmutil: listlocalsnapshotdates answers `listing`; deletelocalsnapshots fails for the dates in `refuse`."""

    def __init__(self, listing="", refuse=()):
        self.listing, self.refuse, self.calls = listing, set(refuse), []

    def __call__(self, argv, **kwargs):
        self.calls.append(argv)
        if argv[1] == "listlocalsnapshotdates":
            return done(stdout=self.listing)
        return done(1, stderr="Failed to delete local snapshot") if argv[2] in self.refuse else done()


class FakeLaunchctl:
    """launchctl: bootout fails as for a job not loaded; print answers `prints` in turn, then 113
    (job not loaded); bootstrap answers `bootstraps` (returncode, stderr) in turn, then success. Sleeps are recorded,
    not slept."""

    def __init__(self, prints=(), bootstraps=()):
        self.prints, self.bootstraps = iter(prints), iter(bootstraps)
        self.calls, self.sleeps = [], []

    def run(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        if argv[1] == "bootout":
            return done(1, stderr="not loaded")
        if argv[1] == "print":
            # An unbounded poll fails here instead of hanging the test.
            assert sum(c[0][1] == "print" for c in self.calls) <= 300, "print polling did not stop at the bound"
            return done(next(self.prints, 113))
        if argv[1] == "bootstrap":
            rc, stderr = next(self.bootstraps, (0, ""))
            return done(rc, stderr=stderr)
        raise AssertionError(f"unexpected command: {argv}")

    def sleep(self, seconds):
        self.sleeps.append(seconds)


PARTS = (("sweep_queue", "queue"), ("disk_emergency", "emergency"), ("sweep_disk", "disk"),
         ("sweep_stale_targets", "stale"), ("prune_reused_trees", "prune"))


def pass_parts(stack, queue, ran, fail=None):
    """Record the pass's parts; the named failure raises after recording its call.
    Free space reads 200 GB and the queue is `queue`."""
    check = module("check")
    def part(attr, name):
        def run(*args, **kwargs):
            ran.append(name)
            if fail and fail[0] == attr:
                raise fail[1]
        return run

    for attr, name in PARTS:
        stack.enter_context(patch.object(check, attr, side_effect=part(attr, name), create=True))
    stack.enter_context(patch.object(check, "free_gb", return_value=200))
    stack.enter_context(patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(queue)}))
