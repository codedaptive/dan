import dataclasses
import importlib
import plistlib
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from dan.fakes.launchd import LaunchctlCommands
from dan.model.queue import ReinstallResult
from dan.model.jobs import old_label
from dan.program.services import launchctl


ROOT = Path(__file__).resolve().parents[2]
PLIST = Path("/tmp/sample.plist")
BOOTOUT = ("run", ["launchctl", "bootout", "gui/501/sample"])
PRINT = ("run", ["launchctl", "print", "gui/501/sample"])
BOOTSTRAP = ("run", ["launchctl", "bootstrap", "gui/501", "/tmp/sample.plist"])


def polls(count, sleep=0.2, event=PRINT):
    """count prints of the target with a sleep between each two, none after the last."""
    return [event, ("sleep", sleep)] * (count - 1) + [event]


@pytest.mark.parametrize("prints, target, options, events", [
    pytest.param([113], "gui/501/sample", {}, polls(1), id="gone-first"),
    pytest.param([0, 0, 113], "gui/501/sample", {}, polls(3), id="gone-third"),
    pytest.param([0, 113], "target", {"poll_s": 0.5},
                 polls(2, 0.5, ("run", ["launchctl", "print", "target"])), id="custom-poll"),
    pytest.param([0] * 150 + [1], "gui/501/sample", {}, polls(151), id="polls-past-150-until-unloaded"),
])
def test_wait_for_bootout(prints, target, options, events):
    fake = LaunchctlCommands.for_polling(prints=prints)
    assert launchctl(501, run=fake.run, sleep=fake.sleep, **options).wait_for_bootout(target) is True
    assert fake.events == events


@pytest.mark.parametrize("bootstraps, options, expected, events", [
    pytest.param([(0, "")], {}, None, [BOOTSTRAP], id="success"),
    pytest.param([(5, "first"), (0, "")], {}, None, [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="retry-success"),
    pytest.param([(5, "first"), (7, " bootstrap failure 2 \n")], {"retry_s": 3.5}, "bootstrap failure 2",
                 [BOOTSTRAP, ("sleep", 3.5), BOOTSTRAP], id="retry-failure"),
    pytest.param([(5, "first"), (7, "  \n")], {}, "", [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="empty-stderr"),
])
def test_bootstrap(bootstraps, options, expected, events):
    fake = LaunchctlCommands.for_polling(bootstraps=bootstraps)
    assert launchctl(501, run=fake.run, sleep=fake.sleep, **options).bootstrap("gui/501", PLIST) == expected
    assert fake.events == events


def bootstrap_failed(stderr):
    return lambda reason: reason.startswith("launchctl bootstrap failed:") and reason.partition(":")[2].strip() == stderr


@pytest.mark.parametrize("label, fake, options, installed, reason, events, old_removed", [
    pytest.param("sample", dict(prints=[0, 0, 113], bootout=5), {}, True, None,
                 [BOOTOUT, *polls(3), BOOTSTRAP], False, id="waits-for-unload-ignores-bootout-failure"),
    pytest.param("sample", dict(bootstraps=[(5, "first"), (0, "")]), {}, True, None,
                 [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], False, id="retries-bootstrap-after-delay"),
    pytest.param("sample", dict(bootstraps=[(5, "first"), (7, " bootstrap failure 2 \n")]), {}, False,
                 bootstrap_failed("bootstrap failure 2"), [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP],
                 False, id="second-bootstrap-fails"),
    pytest.param("sample", dict(bootstraps=[(5, "first"), (7, "")]), {}, False,
                 bootstrap_failed(""), [BOOTOUT, PRINT, BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP],
                 False, id="second-bootstrap-fails-empty-stderr"),
    pytest.param("com.codeteam.codeteam-land.x", dict(bootout=0, prints=[113, 113]), {}, True, None, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "bootout", "gui/501/com.codeteam.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.codeteam.codeteam-land.x"]), BOOTSTRAP,
    ], True, id="retires-old-before-new-bootout"),
    pytest.param("com.codeteam.codeteam-land.x", dict(bootout=5, prints=[0]), {}, False,
                 lambda reason: "com.bob.codeteam-land.x" in reason, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
    ], True, id="refused-keeps-running-job"),
    pytest.param("com.bob.codeteam-land.x", dict(bootout=5, prints=[113]), {}, True, None, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]), BOOTSTRAP,
    ], False, id="old-prefix-does-not-retire"),
])
def test_reinstall(tmp_path, label, fake, options, installed, reason, events, old_removed):
    agents = tmp_path / "agents"
    agents.mkdir()
    plist = agents / "job.plist"
    old = agents / "com.bob.codeteam-land.x.plist"
    plist.write_text("new")
    old.write_text("old")
    fake = LaunchctlCommands.for_polling(**fake)
    result = launchctl(501, run=fake.run, sleep=fake.sleep, **options).reinstall(label, plist)
    assert result.installed is installed
    assert result.reason is None if reason is None else reason(result.reason)
    assert fake.events == [("run", ["launchctl", "bootstrap", "gui/501", str(plist)])
                           if event == BOOTSTRAP else event for event in events]
    assert old.exists() is not old_removed
    assert plist.read_text() == "new"


@pytest.mark.parametrize("operation", ["wait", "bootstrap", "reinstall"])
def test_launchctl_kwargs_for_each_operation(operation):
    fake = LaunchctlCommands.for_polling(prints=[0, 113], bootstraps=[(5, "first"), (0, "")])
    if operation == "wait":
        assert launchctl(501, run=fake.run, sleep=fake.sleep).wait_for_bootout("gui/501/sample") is True
    elif operation == "bootstrap":
        assert launchctl(501, run=fake.run, sleep=fake.sleep).bootstrap("gui/501", PLIST) is None
    else:
        assert launchctl(501, run=fake.run, sleep=fake.sleep).reinstall("sample", PLIST).installed is True
    assert [kwargs for _, kwargs in fake.calls] == [{"capture_output": True, "text": True}] * len(fake.calls)
    assert len(fake.calls) >= 2


@pytest.mark.parametrize("call, result, events", [
    pytest.param(lambda: launchctl(501).wait_for_bootout("gui/501/sample"), True, polls(2), id="wait"),
    pytest.param(lambda: launchctl(501).bootstrap("gui/501", PLIST), None,
                 [BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="bootstrap"),
    pytest.param(lambda: launchctl(501).reinstall("sample", PLIST), ReinstallResult(True, None),
                 [BOOTOUT, *polls(2), BOOTSTRAP, ("sleep", 2.0), BOOTSTRAP], id="reinstall"),
])
def test_default_seams_are_resolved_at_call_time(monkeypatch, call, result, events):
    fake = LaunchctlCommands.for_polling(prints=[0, 113], bootstraps=[(5, "first"), (0, "")])
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(time, "sleep", fake.sleep)
    assert call() == result
    assert fake.events == events


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    assert callable(importlib.reload(sys.modules["dan.program.services"]).launchctl)


def test_result_is_frozen_and_success_reason_defaults_to_none():
    result = ReinstallResult(True)
    assert (result.installed, result.reason) == (True, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.installed = False


@pytest.mark.parametrize("files, program, expected", [
    pytest.param({"job.plist": {"Label": "com.bob.x", "ProgramArguments": ["env", "/opt/worker"]}},
                 Path("/opt/worker"), [("com.bob.x", "job.plist")], id="program-match"),
    pytest.param({"a.plist": {"Label": "com.bob.a", "ProgramArguments": ["/opt/other"]},
                  "b.plist": {"Label": "com.bob.b"}},
                 None, [("com.bob.a", "a.plist"), ("com.bob.b", "b.plist")], id="any-program"),
    pytest.param({"job.plist": {"Label": "com.bob.x", "ProgramArguments": ["/opt/other"]}},
                 Path("/opt/worker"), [], id="other-program"),
    pytest.param({"job.plist": {"Label": "com.codeteam.x"}}, None, [], id="other-prefix"),
    pytest.param({"job.plist": {"Label": "com.bobby.x"}}, None, [], id="prefix-dot-boundary"),
    pytest.param({"different.plist": {"Label": "com.bob.x"}},
                 None, [("com.bob.x", "different.plist")], id="filename-differs"),
    pytest.param({"bad.plist": b"not a plist", "array.plist": ["com.bob.x"],
                  "no-label.plist": {"ProgramArguments": ["/opt/worker"]},
                  "good.plist": {"Label": "com.bob.good"}},
                 None, [("com.bob.good", "good.plist")], id="malformed-skipped"),
    pytest.param({"z.plist": {"Label": "com.bob.a"}, "a.plist": {"Label": "com.bob.z"},
                  "m.plist": {"Label": "com.bob.m"}},
                 None, [("com.bob.z", "a.plist"), ("com.bob.m", "m.plist"),
                        ("com.bob.a", "z.plist")], id="filename-order"),
])
def test_old_prefix_labels(tmp_path, files, program, expected):
    for name, contents in files.items():
        with (tmp_path / name).open("wb") as stream:
            if isinstance(contents, bytes):
                stream.write(contents)
            else:
                plistlib.dump(contents, stream)
    assert launchctl(501).installed_jobs("com.bob", tmp_path, program) == [
        (label, tmp_path / name) for label, name in expected
    ]


@pytest.mark.parametrize("bootout, prints, old_present, expected, events", [
    pytest.param(0, [0, 0, 113], True, True, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        *polls(3, event=("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"])),
    ], id="bootout-waits"),
    pytest.param(1, [113], True, True, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
    ], id="failed-bootout-not-loaded"),
    pytest.param(1, [0], True, False, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
    ], id="failed-bootout-still-loaded"),
    pytest.param(1, [113], False, True, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
    ], id="no-old-plist"),
    pytest.param(1, [113], "with-suffixed", True, [
        ("run", ["launchctl", "bootout", "gui/501/com.bob.codeteam-land.x"]),
        ("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"]),
    ], id="matching-label-different-filename"),
])
def test_retire_old_label(tmp_path, bootout, prints, old_present, expected, events):
    old = tmp_path / "com.bob.codeteam-land.x.plist"
    new = tmp_path / "com.codeteam.codeteam-land.x.plist"
    if old_present:
        old.write_text("old")
    if old_present == "with-suffixed":
        for name, label in [("suffixed.plist", "com.bob.codeteam-land.x"),
                            ("other.plist", "com.bob.codeteam-land.y")]:
            with (tmp_path / name).open("wb") as stream:
                plistlib.dump({"Label": label}, stream)
    new.write_text("new")
    fake = LaunchctlCommands.for_polling(bootout=bootout, prints=prints)
    assert launchctl(501, run=fake.run, sleep=fake.sleep).retire_old_label("com.codeteam.codeteam-land.x", tmp_path) is expected
    assert fake.events == events
    assert not old.exists()
    assert new.read_text() == "new"
    if old_present == "with-suffixed":
        assert not (tmp_path / "suffixed.plist").exists()
        with (tmp_path / "other.plist").open("rb") as stream:
            assert plistlib.load(stream) == {"Label": "com.bob.codeteam-land.y"}


def test_retire_old_label_rejects_other_prefix(tmp_path):
    with pytest.raises(ValueError):
        launchctl(501).retire_old_label("com.bob.codeteam-land.x", tmp_path)


@pytest.mark.parametrize("label, expected", [
    pytest.param("com.codeteam.codeteam-land.x", "com.bob.codeteam-land.x", id="new-prefix"),
    pytest.param("com.bob.codeteam-land.x", None, id="old-prefix"),
    pytest.param("com.codeteamx.y", None, id="prefix-without-dot"),
])
def test_old_label(label, expected):
    if expected is None:
        with pytest.raises(ValueError):
            old_label(label)
    else:
        assert old_label(label) == expected


@pytest.mark.parametrize("label, files, expected", [
    pytest.param("com.codeteam.codeteam-land.x", {"com.bob.codeteam-land.x.plist": "other"}, True,
                 id="filename"),
    pytest.param("com.codeteam.codeteam-land.x", {"renamed.plist": "com.bob.codeteam-land.x"}, True,
                 id="plist-label"),
    pytest.param("com.codeteam.codeteam-land.x", {"decoy.plist": "com.bob.codeteam-land.y",
                 "com.codeteam.codeteam-land.x.plist": "com.codeteam.codeteam-land.x"}, False, id="absent"),
    pytest.param("com.bob.codeteam-land.x", {}, None, id="invalid-prefix"),
])
def test_old_job_installed(tmp_path, label, files, expected):
    for name, plist_label in files.items():
        with (tmp_path / name).open("wb") as stream:
            plistlib.dump({"Label": plist_label}, stream)
    if expected is None:
        with pytest.raises(ValueError):
            launchctl(501).old_job_installed(label, tmp_path)
    else:
        assert launchctl(501).old_job_installed(label, tmp_path) is expected


@pytest.mark.parametrize("label, files, prints, expected, events", [
    pytest.param("com.codeteam.codeteam-land.x", {"com.bob.codeteam-land.x.plist": "other"}, [0], True, [],
                 id="filename"),
    pytest.param("com.codeteam.codeteam-land.x", {"renamed.plist": "com.bob.codeteam-land.x"}, [0], True, [],
                 id="plist-label"),
    pytest.param("com.codeteam.codeteam-land.x", {}, [0], True,
                 [("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"])], id="loaded-only"),
    pytest.param("com.codeteam.codeteam-land.x", {}, [], False,
                 [("run", ["launchctl", "print", "gui/501/com.bob.codeteam-land.x"])], id="absent"),
    pytest.param("com.bob.codeteam-land.x", {}, [0], None, [], id="invalid-prefix"),
])
def test_old_job_present(tmp_path, label, files, prints, expected, events):
    for name, plist_label in files.items():
        with (tmp_path / name).open("wb") as stream:
            plistlib.dump({"Label": plist_label}, stream)
    fake = LaunchctlCommands.for_polling(prints=prints)
    if expected is None:
        with pytest.raises(ValueError):
            launchctl(501, run=fake.run).old_job_present(label, tmp_path)
    else:
        assert launchctl(501, run=fake.run).old_job_present(label, tmp_path) is expected
    assert fake.events == events
