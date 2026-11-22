import dataclasses
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
PLIST = Path("/tmp/sample.plist")
BOOTOUT = ("run", ["launchctl", "bootout", "gui/501/sample"])
PRINT = ("run", ["launchctl", "print", "gui/501/sample"])
BOOTSTRAP = ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"])


def load_launchd(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_launchd.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = module
    loader.exec_module(module)
    return module


launchd = load_launchd("codeteam_launchd_under_test")


class FakeLaunchctl:
    def __init__(self, prints=(), bootstraps=(), default_print=113, bootout=1):
        self.prints = iter(prints)
        self.bootstraps = iter(bootstraps)
        self.default_print = default_print
        self.bootout = bootout
        self.events = []
        self.calls = []

    def run(self, argv, **kwargs):
        self.events.append(("run", list(argv)))
        self.calls.append((list(argv), kwargs))
        assert len(self.calls) <= 300, "launchctl call bound exceeded"
        assert argv[0] == "launchctl"
        if argv[1] == "bootout":
            rc, stderr = self.bootout, "bootout failed"
        elif argv[1] == "print":
            rc, stderr = next(self.prints, self.default_print), ""
        elif argv[1] == "bootstrap":
            rc, stderr = next(self.bootstraps, (0, ""))
        else:
            raise AssertionError(f"unexpected launchctl command: {argv}")
        return SimpleNamespace(returncode=rc, stderr=stderr, stdout="")

    def sleep(self, seconds):
        self.events.append(("sleep", seconds))


def polls(count, sleep=0.2, event=PRINT):
    """count prints of the target with a sleep between each two, none after the last."""
    return [event, ("sleep", sleep)] * (count - 1) + [event]


@pytest.mark.parametrize("prints, default, target, options, expected, events", [
    pytest.param([113], 113, "gui/501/sample", {}, True, polls(1), id="gone-first"),
    pytest.param([0, 0, 113], 113, "gui/501/sample", {}, True, polls(3), id="gone-third"),
    pytest.param([], 0, "gui/501/sample", {}, False, polls(100), id="default-bound"),
    pytest.param([], 0, "target", {"polls": 2, "poll_s": 0.5}, False,
                 polls(2, 0.5, ("run", ["launchctl", "print", "target"])), id="custom-bound"),
])
def test_wait_for_bootout(prints, default, target, options, expected, events):
    fake = FakeLaunchctl(prints=prints, default_print=default)
    assert launchd.wait_for_bootout(target, run=fake.run, sleep=fake.sleep, **options) is expected
    assert fake.events == events


@pytest.mark.parametrize("bootstraps, options, expected, events", [
    pytest.param([(0, "")], {}, None, [BOOTSTRAP], id="success"),
    pytest.param([(5, "first"), (0, "")], {}, None, [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="retry-success"),
    pytest.param([(5, "first"), (7, " bootstrap failure 2 \n")], {"retry_s": 3.5}, "bootstrap failure 2",
                 [BOOTSTRAP, ("sleep", 3.5), BOOTSTRAP], id="retry-failure"),
    pytest.param([(5, "first"), (7, "  \n")], {}, "", [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="empty-stderr"),
])
def test_bootstrap(bootstraps, options, expected, events):
    fake = FakeLaunchctl(bootstraps=bootstraps)
    assert launchd.bootstrap("gui/501", PLIST, run=fake.run, sleep=fake.sleep, **options) == expected
    assert fake.events == events


def bootstrap_failed(stderr):
    return lambda reason: reason.startswith("launchctl bootstrap failed:") and reason.partition(":")[2].strip() == stderr


@pytest.mark.parametrize("fake, options, installed, reason, events", [
    pytest.param(dict(prints=[0, 0, 113], bootout=5), {}, True, None, [BOOTOUT, *polls(3), BOOTSTRAP],
                 id="waits-for-unload-ignores-bootout-failure"),
    pytest.param(dict(bootstraps=[(5, "first"), (0, "")]), {}, True, None,
                 [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="retries-bootstrap-after-delay"),
    pytest.param(dict(default_print=0), {"wait_s": 0.6, "poll_s": 0.2}, False,
                 lambda reason: "still loaded 0.6 s after bootout; not reinstalled" in reason, [BOOTOUT, *polls(3)],
                 id="still-loaded-never-bootstraps"),
    pytest.param(dict(default_print=0), {}, False,
                 lambda reason: "still loaded 20 s after bootout; not reinstalled" in reason, [BOOTOUT, *polls(100)],
                 id="still-loaded-default-wait"),
    pytest.param(dict(bootstraps=[(5, "first"), (7, " bootstrap failure 2 \n")]), {}, False,
                 bootstrap_failed("bootstrap failure 2"), [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP],
                 id="second-bootstrap-fails"),
    pytest.param(dict(bootstraps=[(5, "first"), (7, "")]), {}, False,
                 bootstrap_failed(""), [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP],
                 id="second-bootstrap-fails-empty-stderr"),
])
def test_reinstall(fake, options, installed, reason, events):
    fake = FakeLaunchctl(**fake)
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep, **options)
    assert result.installed is installed
    assert result.reason is None if reason is None else reason(result.reason)
    assert fake.events == events


@pytest.mark.parametrize("timeout,expected", [
    (None, {"capture_output": True, "text": True}),
    (15, {"capture_output": True, "text": True, "timeout": 15}),
])
@pytest.mark.parametrize("operation", ["wait", "bootstrap", "reinstall"])
def test_launchctl_kwargs_for_each_operation(operation, timeout, expected):
    fake = FakeLaunchctl(prints=[0, 113], bootstraps=[(5, "first"), (0, "")])
    if operation == "wait":
        assert launchd.wait_for_bootout("gui/501/sample", run=fake.run, sleep=fake.sleep, timeout=timeout) is True
    elif operation == "bootstrap":
        assert launchd.bootstrap("gui/501", PLIST, run=fake.run, sleep=fake.sleep, timeout=timeout) is None
    else:
        assert launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep, timeout=timeout).installed is True
    assert [kwargs for _, kwargs in fake.calls] == [expected] * len(fake.calls)
    assert len(fake.calls) >= 2


@pytest.mark.parametrize("call, result, events", [
    pytest.param(lambda: launchd.wait_for_bootout("gui/501/sample"), True, polls(2), id="wait"),
    pytest.param(lambda: launchd.bootstrap("gui/501", PLIST), None,
                 [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="bootstrap"),
    pytest.param(lambda: launchd.reinstall("sample", PLIST, 501), launchd.ReinstallResult(True, None),
                 [BOOTOUT, *polls(2), BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="reinstall"),
])
def test_default_seams_are_resolved_at_call_time(monkeypatch, call, result, events):
    fake = FakeLaunchctl(prints=[0, 113], bootstraps=[(5, "first"), (0, "")])
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(time, "sleep", fake.sleep)
    assert call() == result
    assert fake.events == events


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    name = "codeteam_launchd_import_test"
    try:
        assert callable(load_launchd(name).reinstall)
    finally:
        sys.modules.pop(name, None)


def test_result_is_frozen_and_success_reason_defaults_to_none():
    result = launchd.ReinstallResult(True)
    assert (result.installed, result.reason) == (True, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.installed = False
