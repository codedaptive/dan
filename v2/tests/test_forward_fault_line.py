# codechi:test zit
import re
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from dan.cli.cmd_say import cmd_say
from dan.cli.cmd_status import cmd_status
from dan.cli.cmd_tail import cmd_tail
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from dan.testing.commands import SayStore, SayTeam, commands


@pytest.fixture
def forwarding(tmp_path, no_live_teams):
    team, store = SayTeam(), SayStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.t.links = ["other"]
    team.t.assistant_links = lambda sender: []
    team.t.link_channel = lambda name: tmp_path / "links" / f"{name}.log"
    team.t.assistant_link_channel = lambda sender, name: tmp_path / "links" / f"{sender}--{name}.log"
    loop.files.write_text(tmp_path / "other.toml", 'product = "other"\n')
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    ports = commands(env={"HOME": str(tmp_path)})
    return team, store, rt, ports


@pytest.mark.parametrize("channel,to,response,note,reason", [
    pytest.param("link:other", "Kong", Result(1, stderr=b"boom"), "forward to other failed: boom", "forward-failed", id="link-failed"),
    pytest.param("general", "Orc-Other", Result(1, stderr=b"boom"), "forward to other failed: boom", "forward-failed", id="general-failed"),
    pytest.param("link:other", "Kong", ProcessError("could not start"), "forward to other failed", "forward-failed", id="link-start-failed"),
    pytest.param("general", "Orc-Other", ProcessError("could not start"), "forward to other failed", "forward-failed", id="general-start-failed"),
    pytest.param("link:other", "Kong", ProcessError("timed out", timeout=30), "forward to other timed out", "forward-timeout", id="link-timeout"),
    pytest.param("general", "Orc-Other", ProcessError("timed out", timeout=30), "forward to other timed out", "forward-timeout", id="general-timeout"),
])
def test_cmd_say_forward_fault(forwarding, tmp_path, channel, to, response, note, reason):
    team, store, rt, ports = forwarding
    ports.env["CODETEAM_SESSION"] = "orc"
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel, sender="Orc-Codeteam", to=to)
    with patch.object(loop.machine.proc, "run", side_effect=[response]) as run:
        cmd_say(ports, team, rt, args)
    assert run.call_count == 1
    assert "CODETEAM_SESSION" not in run.call_args.kwargs["env"]
    assert len(store.rows) == 1
    row = store.get(1)
    assert row["target"] == "ccdan"
    assert row["state"] == "queued"
    assert row["note"].startswith(note)
    lines = ports.files.read_text(fault_log_path(tmp_path)).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.tool, fault.version, fault.minutes_lost) == ("codeteam2", "v2", 0)
    assert fault.reason == reason
    if channel == "link:other":
        assert not ports.files.exists(team.t.link_channel("other"))


@pytest.mark.parametrize("target", ["codeteam", "ccdan"])
@pytest.mark.parametrize("channel,to,second,state,note", [
    pytest.param("link:other", "Kong", "fail", "queued", None, id="link-fails-again"),
    pytest.param("general", "Orc-Other", "fail", "queued", None, id="general-fails-again"),
    pytest.param("link:other", "Kong", "start-fail", "queued", None, id="link-start-fails-again"),
    pytest.param("link:other", "Kong", "success", "delivered", "forwarded to other", id="link-succeeds"),
    pytest.param("link:other", "Kong", "link-removed", "delivered", "forwarded to other", id="link-removed"),
    pytest.param("general", "Orc-Other", "success", "delivered", "forwarded to other", id="general-succeeds"),
    pytest.param("link:other", "Kong", "remote-queued", "delivered", "queued for alpha", id="link-remote-queued"),
    pytest.param("general", "Orc-Other", "remote-queued", "delivered", "queued for alpha", id="general-remote-queued"),
    pytest.param("link:other", "Kong", "skip-delivered", "delivered", "forward to other failed", id="delivered-not-retried"),
    pytest.param("link:other", "Kong", "skip-held", "held", "forward to other failed", id="held-not-retried"),
    pytest.param("link:other", "Kong", "skip-dropped", "dropped", "forward to other failed", id="dropped-not-retried"),
    pytest.param("link:other", "Kong", "skip-note", "queued", "unrelated", id="other-note-not-retried"),
])
def test_retry_forwards(forwarding, tmp_path, channel, to, second, state, note, target):
    from dan.cli.retry_forwards import retry_forwards

    team, store, rt, ports = forwarding
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel, sender="Orc-Codeteam", to=to)
    response = ProcessError("could not start") if second == "start-fail" else (
        Result(1, stderr=b"boom") if second == "fail" else Result(
            0, stdout=b"2026-12-20 14:33 | queued for alpha | general Orc-Codeteam NOTE orc\n"
            if second == "remote-queued" else b""))
    with patch.object(loop.machine.proc, "run", side_effect=[Result(1, stderr=b"boom"), response]) as run:
        cmd_say(ports, team, rt, args)
        first_argv = run.call_args.args[0]
        store.rows[1]["target"] = target
        if second.startswith("skip-"):
            store.mark(1, state, note)
        if second == "link-removed":
            team.t.links = []
        retry_forwards(ports, team, rt)
    row = store.get(1)
    assert len(store.rows) == 1
    assert row["state"] == state
    if second in ("fail", "start-fail"):
        assert row["note"].startswith("forward to other failed")
    else:
        assert row["note"] == note
    if second.startswith("skip-"):
        assert run.call_count == 1
    else:
        assert run.call_count == 2
        assert run.call_args.args[0] == first_argv
    lines = ports.files.read_text(fault_log_path(tmp_path)).splitlines()
    assert len(lines) == (2 if second in ("fail", "start-fail") else 1)
    if second in ("fail", "start-fail"):
        fault = parse_fault_line(lines[-1])
        assert fault is not None and fault.reason == "forward-failed"
    if channel == "link:other" and second in ("success", "remote-queued"):
        content = ports.files.read_text(team.t.link_channel("other"))
        assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d \| Orc-Codeteam \| NOTE Kong \| hello\n", content)
    if second == "link-removed":
        assert not ports.files.exists(team.t.link_channel("other"))


@pytest.mark.parametrize("targets", [("codeteam", "ccdan"), ("ccdan", "codeteam")])
@pytest.mark.parametrize("failure,calls,states,note,reason", [
    pytest.param(ProcessError("timed out", timeout=30), 1, ["queued", "queued"], "forward to other timed out", "forward-timeout", id="timeout"),
    pytest.param(ProcessError("could not start"), 2, ["queued", "delivered"], "forward to other failed", "forward-failed", id="start-failure"),
])
def test_retry_forwards_failed_retry_fault_line(forwarding, tmp_path, targets, failure, calls, states, note, reason):
    from dan.cli.retry_forwards import retry_forwards

    team, store, rt, ports = forwarding
    args = SimpleNamespace(type="NOTE", text=["hello"], channel="general", sender="Orc-Codeteam", to="Orc-Other")
    with patch.object(loop.machine.proc, "run", side_effect=[Result(1, stderr=b"boom"), Result(1, stderr=b"boom"),
                                                            failure, Result(0)]) as run:
        cmd_say(ports, team, rt, args)
        cmd_say(ports, team, rt, args)
        store.rows[1]["target"], store.rows[2]["target"] = targets
        lines = ports.files.read_text(fault_log_path(tmp_path)).splitlines()
        assert len(lines) == 2
        run.reset_mock()
        retry_forwards(ports, team, rt)
    assert run.call_count == calls
    assert len(store.rows) == 2
    assert [store.get(i)["state"] for i in (1, 2)] == states
    assert store.get(1)["note"].startswith(note)
    after = ports.files.read_text(fault_log_path(tmp_path)).splitlines()
    assert len(after) == len(lines) + 1
    assert after[:-1] == lines
    fault = parse_fault_line(after[-1])
    assert fault is not None and fault.reason == reason


@pytest.mark.parametrize("target", ["codeteam", "ccdan"])
@pytest.mark.parametrize("note", ["queued for alpha", "forward to other failed: boom"])
def test_cmd_tail_forward_note(tmp_path, capsys, note, target):
    store = SayStore()
    store.add("general", "Orc-Codeteam", "NOTE", "Orc-Other", target, "hello")
    store.mark(1, "queued", note)
    ports = commands(env={"HOME": str(tmp_path)})
    with patch.object(ports.clock, "sleep", side_effect=KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            cmd_tail(ports, None, SimpleNamespace(store=store), SimpleNamespace(lines=20))
    assert capsys.readouterr().out.splitlines()[0].endswith(f" ({note})")


@pytest.mark.parametrize("target", ["codeteam", "ccdan"])
@pytest.mark.parametrize("note", ["queued for alpha", "forward to other failed: boom", None])
def test_cmd_status_forward_note(tmp_path, capsys, note, target):
    store = SayStore()
    if note:
        store.add("general", "Orc-Codeteam", "NOTE", "Orc-Other", target, "hello")
        store.mark(1, "queued", note)
    team = SimpleNamespace(dir=tmp_path, product="codeteam", herdr_session="herdr", cap=1,
                           load_state=Mock(return_value={}), halted=Mock(return_value=False), sessions=Mock(return_value=[]))
    rt = SimpleNamespace(store=store, workspace=Mock(return_value=None), loop_alive=Mock(return_value=False))
    cmd_status(commands(env={"HOME": str(tmp_path)}), team, rt, SimpleNamespace())
    lines = capsys.readouterr().out.splitlines()
    if note:
        assert "  forwards (latest):" in lines
        index = lines.index("  forwards (latest):")
        assert "#1" in lines[index + 1]
        assert note in lines[index + 1]
    else:
        assert "  forwards (latest):" not in lines
