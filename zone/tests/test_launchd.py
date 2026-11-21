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


def load_launchd(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_launchd.py"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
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


def test_constants():
    assert (launchd.POLLS, launchd.POLL_S, launchd.RETRY_S) == (100, 0.2, 2.0)


@pytest.mark.parametrize("prints, default, target, options, expected, events", [
    pytest.param([113], 113, "gui/501/sample", {}, True,
                 [("run", ["launchctl", "print", "gui/501/sample"])], id="gone-first"),
    pytest.param([0, 0, 113], 113, "gui/501/sample", {}, True,
                 [("run", ["launchctl", "print", "gui/501/sample"]), ("sleep", 0.2)] * 2
                 + [("run", ["launchctl", "print", "gui/501/sample"])], id="gone-third"),
    pytest.param([], 0, "gui/501/sample", {}, False,
                 [("run", ["launchctl", "print", "gui/501/sample"]), ("sleep", 0.2)] * 99
                 + [("run", ["launchctl", "print", "gui/501/sample"])], id="default-bound"),
    pytest.param([], 0, "target", {"polls": 2, "poll_s": 0.5}, False,
                 [("run", ["launchctl", "print", "target"]), ("sleep", 0.5),
                  ("run", ["launchctl", "print", "target"])], id="custom-bound"),
])
def test_wait_for_bootout(prints, default, target, options, expected, events):
    fake = FakeLaunchctl(prints=prints, default_print=default)
    assert launchd.wait_for_bootout(target, run=fake.run, sleep=fake.sleep, **options) is expected
    assert fake.events == events


@pytest.mark.parametrize("bootstraps, options, expected, events, calls", [
    pytest.param([(0, "")], {}, None,
                 [("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"])], 1, id="success"),
    pytest.param([(5, "first"), (0, "")], {}, None,
                 [("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]), ("sleep", 2.0),
                  ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"])], 2, id="retry-success"),
    pytest.param([(5, "first"), (7, " bootstrap failure 2 \n")], {"retry_s": 3.5}, "bootstrap failure 2",
                 [("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]), ("sleep", 3.5),
                  ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"])], 2, id="retry-failure"),
    pytest.param([(5, "first"), (7, "  \n")], {}, "", None, 2, id="empty-stderr"),
])
def test_bootstrap(bootstraps, options, expected, events, calls):
    fake = FakeLaunchctl(bootstraps=bootstraps)
    assert launchd.bootstrap("gui/501", PLIST, run=fake.run, sleep=fake.sleep, **options) == expected
    if events is not None:
        assert fake.events == events
    assert len(fake.calls) == calls


def test_reinstall_waits_for_unload_and_ignores_bootout_failure():
    fake = FakeLaunchctl(prints=[0, 0, 113], bootout=5)
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep)
    assert result == launchd.ReinstallResult(True, None)
    assert fake.events == [
        ("run", ["launchctl", "bootout", "gui/501/sample"]),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("sleep", 0.2),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("sleep", 0.2),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
    ]


def test_reinstall_retries_bootstrap_after_delay():
    fake = FakeLaunchctl(bootstraps=[(5, "first"), (0, "")])
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep)
    assert result == launchd.ReinstallResult(True, None)
    assert fake.events == [
        ("run", ["launchctl", "bootout", "gui/501/sample"]),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
        ("sleep", 2.0),
        ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
    ]


def test_reinstall_still_loaded_never_bootstraps():
    fake = FakeLaunchctl(default_print=0)
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep, wait_s=0.6, poll_s=0.2)
    assert result.installed is False
    assert "bootout" in result.reason
    assert "0.6" in result.reason.split()
    assert fake.events == [
        ("run", ["launchctl", "bootout", "gui/501/sample"]),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("sleep", 0.2),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("sleep", 0.2),
        ("run", ["launchctl", "print", "gui/501/sample"]),
    ]


def test_reinstall_default_wait_failure_reason():
    fake = FakeLaunchctl(default_print=0)
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep)
    assert result.installed is False
    assert "bootout" in result.reason
    assert "20" in result.reason.split()
    assert len(fake.calls) == 101
    assert all(argv[1] == "print" for argv, _ in fake.calls[1:])


@pytest.mark.parametrize("stderr,expected_stderr", [
    pytest.param(" bootstrap failure 2 \n", "bootstrap failure 2", id="stderr"),
    pytest.param("", "", id="empty-stderr"),
])
def test_reinstall_reports_second_bootstrap_failure(stderr, expected_stderr):
    fake = FakeLaunchctl(bootstraps=[(5, "first"), (7, stderr)])
    result = launchd.reinstall("sample", PLIST, 501, run=fake.run, sleep=fake.sleep)
    assert result.installed is False
    assert "launchctl" in result.reason
    assert "bootstrap" in result.reason
    assert result.reason.partition(":")[2].strip() == expected_stderr
    assert fake.events == [
        ("run", ["launchctl", "bootout", "gui/501/sample"]),
        ("run", ["launchctl", "print", "gui/501/sample"]),
        ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
        ("sleep", 2.0),
        ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
    ]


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


@pytest.mark.parametrize("operation", ["wait", "bootstrap", "reinstall"])
def test_default_seams_are_resolved_at_call_time(monkeypatch, operation):
    fake = FakeLaunchctl(prints=[0, 113], bootstraps=[(5, "first"), (0, "")])
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(time, "sleep", fake.sleep)
    if operation == "wait":
        assert launchd.wait_for_bootout("gui/501/sample") is True
        assert fake.events == [
            ("run", ["launchctl", "print", "gui/501/sample"]), ("sleep", 0.2),
            ("run", ["launchctl", "print", "gui/501/sample"]),
        ]
    elif operation == "bootstrap":
        assert launchd.bootstrap("gui/501", PLIST) is None
        assert fake.events == [
            ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]), ("sleep", 2.0),
            ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
        ]
    else:
        assert launchd.reinstall("sample", PLIST, 501) == launchd.ReinstallResult(True, None)
        assert fake.events == [
            ("run", ["launchctl", "bootout", "gui/501/sample"]),
            ("run", ["launchctl", "print", "gui/501/sample"]), ("sleep", 0.2),
            ("run", ["launchctl", "print", "gui/501/sample"]),
            ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]), ("sleep", 2.0),
            ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"]),
        ]


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    name = "codeteam_launchd_import_test"
    try:
        module = load_launchd(name)
        assert module.POLLS == 100
    finally:
        sys.modules.pop(name, None)


def test_result_is_frozen_and_success_reason_defaults_to_none():
    result = launchd.ReinstallResult(True)
    assert result.installed is True
    assert result.reason is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.installed = False
