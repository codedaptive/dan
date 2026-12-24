# codechi:test rit
"""`say` refuses a FROM that is not the sending session (CODETEAM_SESSION) and records each message once
(2026-11-12: a message for the creator was recorded twice, once as the creator's mail and again as mail for no session,
so general.log showed it twice). The store, herdr and the team are fakes."""
from dan.testing.commands import SayStore as FakeStore, SayTeam as FakeTeam, commands
from dan.cli.cmd_say import cmd_say
from dan.model.process import Result
from dan.testing import scheduler as loop
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.model.mail import FLAG_NO_WAKE
from dan.team.constants import CODETEAM2

pytestmark = pytest.mark.usefixtures("no_live_teams")


def say(to, kind="NOTE", text="hello", sender="Orc-Codeteam"):
    team, rt = FakeTeam(), SimpleNamespace(store=FakeStore(), herdr=SimpleNamespace(notify=lambda *a: None))
    ports = commands()
    cmd_say(ports, team, rt, SimpleNamespace(type=kind, text=[text], channel="general", sender=sender, to=to))
    inbox = ports.files.read_text(ports.inbox).splitlines() if ports.files.exists(ports.inbox) else []
    return team, rt.store, inbox


@pytest.mark.parametrize("to, kind, text, sender, rows, logged, inbox_count, mark", [
    pytest.param("creator", "NOTE", "hello", "Orc-Codeteam", [("creator", "ccdan", "hello")],
                 [("NOTE", "creator", "hello")], 1, None, id="creator"),
    pytest.param("creator,Kong", "NOTE", "hello", "Orc-Codeteam",
                 [("creator", "ccdan", "hello"), ("creator,Kong", "kong", "hello")], None, 1, None,
                 id="creator-and-session"),
    pytest.param("codeteam", "ANSWER", "idle: nothing open", "Orc-Codeteam",
                 [("codeteam", "ccdan", "idle: nothing open")], None, 0, "for codeteam; no session",
                 id="answer-codeteam"),
    pytest.param("ccdan", "ANSWER", "idle: nothing open", "Orc-Codeteam",
                 [("ccdan", "ccdan", "idle: nothing open")], None, 0, "for codeteam; no session",
                 id="answer-ccdan"),
    pytest.param("CCDan", "ANSWER", "idle: nothing open", "Orc-Codeteam",
                 [("CCDan", "ccdan", "idle: nothing open")], None, 0, "for codeteam; no session",
                 id="answer-ccdan-case"),
    pytest.param("creator", "ANSWER", "#4371: confirmed", "Orc-Codeteam",
                 [("creator", "ccdan", "#4371: confirmed")], None, 1, None, id="answer-creator"),
    pytest.param("Orc-Codeteam-jj", "NOTE", "hello", "Kong", [("Orc-Codeteam-jj", "orc", "hello")],
                 None, None, None, id="other-sender-fallback"),
])
def test_cmd_say_delivery(to, kind, text, sender, rows, logged, inbox_count, mark):
    try:
        team, store, inbox = say(to, kind=kind, text=text, sender=sender)
    except SystemExit as exc:
        assert False, f"say unexpectedly refused: {exc}"
    assert store.deliveries == rows
    if logged is not None:
        assert team.logged == logged
    if inbox_count == 0:
        assert inbox == []
    elif inbox_count is not None:
        assert len(inbox) == inbox_count
    if mark is not None:
        assert store.marks[-1][2] == mark


@pytest.mark.parametrize("to,no_wake,expected", [
    pytest.param("all", False, [FLAG_NO_WAKE, FLAG_NO_WAKE], id="orchestrator-broadcast"),
])
def test_say_no_wake_flags(to, no_wake, expected):
    team, store = FakeTeam(), FakeStore()
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel="general", sender="Orc-Codeteam",
                           to=to, no_wake=no_wake)
    cmd_say(commands(), team, rt, args)
    assert store.add_flags == expected
    assert [(mid, state, note) for mid, state, note, _ in store.marks] == [
        (1, "queued", "broadcast"), (2, "queued", "broadcast")]
    assert all(not flags & FLAG_NO_WAKE for _, _, _, flags in store.marks)


@pytest.mark.parametrize("channel,to,no_wake,refused,symlink", [
    pytest.param("external", "Kong", True, True, False, id="external-refused"),
    pytest.param("general", "Orc-Other", True, False, False, id="forward-no-wake"),
    pytest.param("general", "Orc-Other", False, False, False, id="forward-plain"),
    pytest.param("general", "Orc-Jin", False, False, True, id="forward-symlink-resolved"),
])
def test_say_no_wake_routing(tmp_path, channel, to, no_wake, refused, symlink):
    team, store = FakeTeam(), FakeStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    manifest = tmp_path / "other.toml"
    loop.files.write_text(manifest, 'product = "other"\n')
    if symlink:
        manifest = tmp_path / "team-jin" / "jin.toml"
        loop.files.ensure_folder(manifest.parent)
        loop.files.write_text(manifest, 'product = "jin"\n')
        loop.files.symlink(tmp_path / "jin-team.toml", manifest)
    team.t.assistants = {"external": object()}
    team.t.links = ["other"]
    team.t.assistant_links = lambda sender: []
    team.t.assistant_channel = lambda name: name
    team.t.link_channel = lambda name: name
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel, sender="Orc-Codeteam",
                           to=to, no_wake=no_wake)
    ports = commands()
    with patch.object(loop.machine.proc, "run", return_value=Result(0)) as run:
        if refused:
            with pytest.raises(SystemExit) as exc:
                cmd_say(ports, team, rt, args)
            assert "--no-wake" in str(exc.value)
            ports.post.assert_not_called()
        else:
            error = None
            try:
                cmd_say(ports, team, rt, args)
            except SystemExit as exc:
                error = exc
            assert error is None
            assert team.logged == [("NOTE", to, "hello")]
            argv = run.call_args.args[0]
            assert argv[:2] == [str(CODETEAM2), "say"]
            assert argv[2] == str(manifest)
            assert ("--no-wake" in argv) == no_wake
            if symlink:
                assert store.marks[-1][2] == "forwarded to jin"
            if no_wake:
                assert argv.index("--no-wake") > 2


@pytest.mark.parametrize("kind", ["RULING", "ruling"])
def test_cmd_say_refuses_ruling(kind):
    # No team and no store: the refusal comes before either is touched, so a type that got past it fails here.
    with pytest.raises(SystemExit) as exc:
        cmd_say(commands(), None, None, SimpleNamespace(type=kind, text=["hello"], channel="general",
                                                sender="Orc-Codeteam", to="Kong"))
    assert str(exc.value) == "type must be one of REQUEST, ANSWER, NOTE, STATUS, BUG, PUSHED, DONE, READY"


class SayTest(unittest.TestCase):
    def test_a_name_that_would_reach_no_one_is_refused_and_nothing_is_recorded(self):
        # D496: from the orchestrator, a name no session has fell back to the orchestrator itself and was dropped.
        with self.assertRaises(SystemExit) as refused:
            say("Orc-Codeteam-jj", kind="DONE", text="#4387 is live")
        self.assertIn("no session named Orc-Codeteam-jj", str(refused.exception.code))
        self.assertIn("nothing was sent", str(refused.exception.code))

    def test_a_refused_name_in_a_list_stops_the_whole_message(self):
        team, rt = FakeTeam(), SimpleNamespace(store=FakeStore(), herdr=SimpleNamespace(notify=lambda *a: None))
        with self.assertRaises(SystemExit):
            cmd_say(commands(), team, rt, SimpleNamespace(type="NOTE", text=["x"], channel="general", sender="Orc-Codeteam",
                                                  to="Kong,Orc-Codeteam-jj"))
        self.assertEqual((rt.store.deliveries, team.logged), ([], []))

@pytest.mark.parametrize(
    "env,manifest,sender,to,got,expect",
    [
        pytest.param({"CODETEAM_SESSION": "kong"}, None, "Kong", "Orc-Codeteam", "orc", None, id="match-sends"),
        pytest.param({"CODETEAM_SESSION": "kong"}, None, "Orc-Codeteam", "Kong", None,
                     "codeteam2 say /nonexistent/teams/codeteam.toml general Kong NOTE Kong hello",
                     id="mismatch-refused"),
        pytest.param({}, None, "Orc-Codeteam", "Kong", "kong", None, id="unset-sends"),
        pytest.param({"CODETEAM_SESSION": "foo"}, None, "Nagatha", "Kong", None, "CODETEAM_SESSION=foo",
                     id="unknown-session-refused"),
        pytest.param({"CODETEAM_SESSION": "kong"}, None, "codeteam", "Kong", "kong", None, id="codeteam-sends"),
        pytest.param({"CODETEAM_SESSION": "kong"}, None, "ccdan", "Kong", "kong", None, id="ccdan-sends"),
        pytest.param({"CODETEAM_SESSION": "kong"}, None, "CCDan", "Kong", "kong", None, id="ccdan-case-sends"),
        pytest.param({"CODETEAM_SESSION": "orc"}, "/x/teams/other.toml", "Orc-Other", "Kong", "kong", None,
                     id="other-team-sends"),
        pytest.param({"CODETEAM_SESSION": "orc"}, "/x/teams/other.toml", "Kong", "Orc-Codeteam", None,
                     "codeteam2 say /nonexistent/teams/codeteam.toml general Orc-Other NOTE Orc-Codeteam hello",
                     id="other-team-mismatch-refused"),
        pytest.param({"CODETEAM_SESSION": "foo"}, "~/t.toml", "Nagatha", "Kong", None,
                     "names no session of team /h/t.toml;", id="tilde-manifest-expanded"),
    ],
)
def test_say_sender_is_session(monkeypatch, env, manifest, sender, to, got, expect):
    loop.files.home = Path("/h")
    team, rt = FakeTeam(), SimpleNamespace(store=FakeStore(), herdr=SimpleNamespace(notify=lambda *a: None))
    orc = SimpleNamespace(key="orc", display="Orc-Other")
    own, loaded = SimpleNamespace(session={"orc": orc, "Orc-Other": orc}.get), []
    if manifest:
        env["CODETEAM_MANIFEST"] = manifest
    ports = commands(env=env, open_team=lambda m: (loaded.append(m), own)[1])
    error = None
    try:
        cmd_say(ports, team, rt, SimpleNamespace(type="NOTE", text=["hello"], channel="general", sender=sender, to=to))
    except SystemExit as exc:
        error = exc.code
    if expect:
        assert error not in (None, 0)
        assert expect in str(error)
    else:
        assert error is None
    assert rt.store.deliveries == ([(to, got, "hello")] if got else [])
    assert team.logged == ([("NOTE", to, "hello")] if got else [])
    assert loaded == ([manifest] if manifest else [])
