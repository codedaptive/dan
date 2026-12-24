# codechi:test zit
"""codeteam-slot's start_runner picks the launchd label from the installed plists and reports when none serves the queue."""
import plistlib

import pytest
from dan.buildq.slot import admission as slot
from dan.model.jobs import PREFIX as LABEL_PREFIX
from dan.model.process import Result
from dan.paths.env_name import env_name

TEAM_LABEL = f"{LABEL_PREFIX}.codeteam-jj-buildq"


def _write_plist(ports, agents, root, label, queue=None):
    plist = {
        "Label": label,
        "ProgramArguments": ["/opt/homebrew/bin/python3", str(root / "bin" / "codeteam-buildq"), "--standby"],
    }
    if queue is not None:
        plist["EnvironmentVariables"] = {env_name("CODETEAM_QUEUE_DIR"): str(queue)}
    ports.files.write_atomic(agents / f"{label}.plist", plistlib.dumps(plist))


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
def test_start_runner(ports, tmp_path, monkeypatch, labels, default_queue, override,
                      returncode, expected_label, reason):
    agents = tmp_path / "agents"
    ports.files.ensure_folder(agents)
    root = ports.root
    q = root / "run" / "queue" if default_queue else tmp_path / "queue"
    for label in labels:
        _write_plist(ports, agents, root, label, None if default_queue else q)

    monkeypatch.setitem(ports.env, "HOME", str(tmp_path))
    if override:
        monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LAUNCH"), override if isinstance(override, str) else "/x/fake-launchctl")
    else:
        monkeypatch.delitem(ports.env, env_name("CODETEAM_BUILDQ_LAUNCH"), raising=False)
    calls = []

    def launch(call):
        calls.append((list(call.argv), call.env))
        return 0, Result(returncode)

    if override:
        ports.proc.programs[str(ports.expand(ports.env[env_name("CODETEAM_BUILDQ_LAUNCH")]))] = launch
    elif expected_label and not returncode:
        ports.launchd.loaded[expected_label] = object()
    result = slot.start_runner(ports, q, agents=agents)
    for label, env in ports.launchd.queue_starts:
        calls.append((["/bin/launchctl", "kickstart", f"gui/{ports.uid}/{label}"], env))

    if reason == "no-label":
        assert calls == []
        assert str(q) in result
        assert "no installed launchd job" in result
        assert env_name("CODETEAM_BUILDQ_LAUNCH") in result
        return

    executable = str(tmp_path / "launch") if isinstance(override, str) else (
        "/x/fake-launchctl" if override else "/bin/launchctl")
    argv = [executable, "kickstart"]
    if expected_label:
        argv.append(f"gui/{ports.uid}/{expected_label}")
    assert len(calls) == 1
    assert calls[0][0] == argv
    assert calls[0][1][env_name("CODETEAM_QUEUE_DIR")] == str(q)
    if reason == "not-loaded":
        assert TEAM_LABEL in result
        assert str(agents / f"{TEAM_LABEL}.plist") in result
    else:
        assert result is None


def test_named_home_launch_and_plist(ports, tmp_path):
    agents = tmp_path / "agents"
    ports.files.ensure_folder(agents)
    _write_plist(ports, agents, ports.root, TEAM_LABEL, "~builder/queue")
    ports.env[env_name("CODETEAM_BUILDQ_LAUNCH")] = "~builder/launch"
    launch = str(tmp_path / "launch")
    ports.proc.programs[launch] = lambda call: (0, Result(0))
    assert slot.start_runner(ports, tmp_path / "queue", agents=agents) is None
    process, = ports.proc.processes.values()
    assert process.invocation.argv == (launch, "kickstart", f"gui/{ports.uid}/{TEAM_LABEL}")


def test_ensure_runner_raises_start_failure(ports, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    monkeypatch.setitem(ports.env, "HOME", str(tmp_path))
    monkeypatch.delitem(ports.env, env_name("CODETEAM_BUILDQ_LAUNCH"), raising=False)
    assert ports.home == tmp_path

    def unexpected(*args, **kwargs):
        pytest.fail("ensure_runner must not launch a process or wait")

    monkeypatch.setattr(ports.proc, "run", unexpected)
    monkeypatch.setattr(ports.clock, "sleep", unexpected)

    with pytest.raises(slot.QueueUnavailable) as exc:
        slot.ensure_runner(ports, q)
    assert str(q) in str(exc.value)
    assert "no installed launchd job" in str(exc.value)
    assert env_name("CODETEAM_BUILDQ_LAUNCH") in str(exc.value)
