"""codeteam-slot's start_runner picks the launchd label from the installed plists and reports when none serves the queue."""
import os
import plistlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from codeteam_runner_jobs import LABEL_PREFIX

TEAM_LABEL = f"{LABEL_PREFIX}.codeteam-jj-buildq"


def _write_plist(agents, root, label, queue=None):
    plist = {
        "Label": label,
        "ProgramArguments": ["/opt/homebrew/bin/python3", str(root / "bin" / "codeteam-buildq"), "--standby"],
    }
    if queue is not None:
        plist["EnvironmentVariables"] = {"CODETEAM_QUEUE_DIR": str(queue)}
    with (agents / f"{label}.plist").open("wb") as f:
        plistlib.dump(plist, f)


@pytest.mark.parametrize(
    "labels,default_queue,override,returncode,expected_label,reason",
    [
        pytest.param([TEAM_LABEL], True, False, 0,
                     TEAM_LABEL, None, id="team-label"),
        pytest.param([], False, False, 0, None, "no-label", id="no-label"),
        pytest.param(["com.b-buildq", "com.a-buildq"], False, False, 0,
                     "com.a-buildq", None, id="several-labels"),
        pytest.param([], False, True, 0, None, None, id="override-no-label"),
        pytest.param([], False, "~/launch", 0, None, None, id="override-home"),
        pytest.param([TEAM_LABEL], True, True, 0,
                     TEAM_LABEL, None, id="override-with-label"),
        pytest.param([TEAM_LABEL], True, False, 113,
                     TEAM_LABEL, "not-loaded", id="not-loaded"),
    ],
)
def test_start_runner(slot, tmp_path, monkeypatch, labels, default_queue, override,
                      returncode, expected_label, reason):
    agents = tmp_path / "agents"
    agents.mkdir()
    root = slot.HERE.parent
    q = root / "run" / "queue" if default_queue else tmp_path / "queue"
    for label in labels:
        _write_plist(agents, root, label, None if default_queue else q)

    monkeypatch.setenv("HOME", str(tmp_path))
    if override:
        monkeypatch.setenv("CODETEAM_BUILDQ_LAUNCH", override if isinstance(override, str) else "/x/fake-launchctl")
    else:
        monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    calls = []
    stderr = f'Could not find service "{TEAM_LABEL}" in domain for user gui: 501'

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, returncode, "", stderr if returncode else "")

    monkeypatch.setattr(slot, "subprocess", SimpleNamespace(run=run))
    result = slot.start_runner(q, agents=agents)

    if reason == "no-label":
        assert calls == []
        assert str(q) in result
        assert "no installed launchd job" in result
        assert "CODETEAM_BUILDQ_LAUNCH" in result
        return

    executable = str(tmp_path / "launch") if isinstance(override, str) else (
        "/x/fake-launchctl" if override else "/bin/launchctl")
    argv = [executable, "kickstart"]
    if expected_label:
        argv.append(f"gui/{os.getuid()}/{expected_label}")
    assert len(calls) == 1
    assert calls[0][0] == argv
    assert calls[0][1]["env"]["CODETEAM_QUEUE_DIR"] == str(q)
    if reason == "not-loaded":
        assert TEAM_LABEL in result
        assert str(agents / f"{TEAM_LABEL}.plist") in result
    else:
        assert result is None


def test_ensure_runner_raises_start_failure(slot, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    q.mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    assert Path.home() == tmp_path

    def unexpected(*args, **kwargs):
        pytest.fail("ensure_runner must not launch a process or wait")

    monkeypatch.setattr(slot, "subprocess", SimpleNamespace(run=unexpected))
    monkeypatch.setattr(slot, "time", SimpleNamespace(time=unexpected, sleep=unexpected))

    with pytest.raises(slot.QueueUnavailable) as exc:
        slot.ensure_runner(q)
    assert str(q) in str(exc.value)
    assert "no installed launchd job" in str(exc.value)
    assert "CODETEAM_BUILDQ_LAUNCH" in str(exc.value)
