import importlib.machinery
import importlib.util
import os
import subprocess
from types import SimpleNamespace

import pytest

import zone_tool.start_runner

LIVE = "/Users/bob/devlop/codeteam/run/queue"
KICKSTART = ["kickstart", "gui/501/com.bob.codeteam-buildq"]


def _load_slot(root):
    loader = importlib.machinery.SourceFileLoader("codeteam_slot", str(root / "bin" / "codeteam-slot"))
    slot = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(slot)
    return slot


@pytest.fixture(params=["zone-tool", "codeteam-slot"])
def client(request, monkeypatch, root):
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.delenv("CODETEAM_QUEUE_DIR", raising=False)
    return zone_tool.start_runner if request.param == "zone-tool" else _load_slot(root)


class OSProxy:
    """os with uid 501, every path accessible, and the given realpath."""
    def __init__(self, realpath=os.path.realpath):
        self.path = SimpleNamespace(**{**vars(os.path), "realpath": realpath})

    def __getattr__(self, name):
        return {"getuid": lambda: 501, "access": lambda *args: True}.get(name) or getattr(os, name)


@pytest.fixture
def launch(patch_zt, client):
    state = SimpleNamespace(calls=[], rc=0, stderr="", error=None)

    def run(args, **kwargs):
        state.calls.append((args, kwargs))
        if state.error:
            raise state.error
        return subprocess.CompletedProcess(args, state.rc, "", state.stderr)

    def no_popen(*args, **kwargs):
        raise AssertionError("runner must not be spawned with Popen")

    patch_zt("subprocess", SimpleNamespace(run=run, Popen=no_popen), modules=[client])
    patch_zt("os", OSProxy(), modules=[client])
    return state


def test_live_queue_kickstarts_launchd(client, launch, patch_zt, tmp_path):
    q = tmp_path / "queue"
    patch_zt("os", OSProxy(lambda path: LIVE if str(path) == str(q) else str(path)), modules=[client])
    assert client.start_runner(q) is None
    [(args, kwargs)] = launch.calls
    assert args == ["/bin/launchctl", *KICKSTART]
    assert kwargs["env"]["CODETEAM_QUEUE_DIR"] == str(q)
    assert kwargs["env"]["CODETEAM_BUILDQ_LOG"] == str(q.parent / "buildq.log")
    assert kwargs["cwd"] == "/"


def test_scratch_queue_without_override_is_refused(client, launch, tmp_path):
    reason = client.start_runner(tmp_path / "queue")
    assert launch.calls == []
    for token in (str(tmp_path / "queue"), LIVE, "com.bob.codeteam-buildq", "CODETEAM_BUILDQ_LAUNCH"):
        assert token in reason


@pytest.mark.parametrize("rc,stderr,error,tokens", [
    pytest.param(0, "", None, None, id="override-kickstarts-scratch-queue"),
    pytest.param(113, 'Could not find service "com.bob.codeteam-buildq" in domain for user gui: 501', None,
                 ["launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.bob.codeteam-buildq.plist"],
                 id="missing-launchd-job-names-bootstrap"),
    pytest.param(1, "Operation not permitted", None, ["exited 1", "Operation not permitted"],
                 id="other-failure-is-not-a-missing-job"),
    pytest.param(0, "", OSError("boom"), ["boom"], id="launch-oserror"),
])
def test_override_launch(client, launch, monkeypatch, tmp_path, rc, stderr, error, tokens):
    monkeypatch.setenv("CODETEAM_BUILDQ_LAUNCH", "/x/fake-launchctl")
    launch.rc, launch.stderr, launch.error = rc, stderr, error
    reason = client.start_runner(tmp_path / "queue")
    assert launch.calls[0][0] == ["/x/fake-launchctl", *KICKSTART]
    if tokens is None:
        assert reason is None
        return
    for token in tokens:
        assert token in reason
    assert ("launchctl bootstrap" in reason) == (rc == 113)


def test_slot_ensure_runner_raises_start_failure(monkeypatch, tmp_path, root):
    slot = _load_slot(root)
    reason = "build-queue runner job com.bob.codeteam-buildq is not loaded in launchd"
    monkeypatch.setattr(slot, "runner_alive", lambda q: False)
    monkeypatch.setattr(slot, "start_runner", lambda q: reason, raising=False)
    monkeypatch.setattr(slot, "subprocess", SimpleNamespace(Popen=lambda *a, **k: pytest.fail("spawned with Popen")))
    with pytest.raises(slot.QueueUnavailable) as exc:
        slot.ensure_runner(tmp_path / "queue")
    assert reason in str(exc.value)
