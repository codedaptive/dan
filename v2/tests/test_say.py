"""`say` refuses a FROM that is not the sending session (CODETEAM_SESSION) and records each message once
(2026-11-12: a message for the creator was recorded twice, once as the creator's mail and again as mail for no session,
so general.log showed it twice). The store, herdr and the team are fakes."""
import importlib
import os
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402
from codeteam2.store import FLAG_NO_WAKE  # noqa: E402
from dan.team.constants import CODETEAM2
from codeteam2.program import v1  # noqa: E402

peers_module = importlib.import_module("codeteam2.cli.peers")


@pytest.fixture(autouse=True)
def no_live_teams(tmp_path, monkeypatch):
    """No test reads the live teams/ folder: the checkout's teams/ is an empty tmp folder unless a test fills it."""
    teams = tmp_path / "teams"
    monkeypatch.setattr(peers_module, "TEAMS", teams)
    return teams


ORC = SimpleNamespace(key="orc", display="Orc-Codeteam")
KONG = SimpleNamespace(key="kong", display="Kong")
BILBY = SimpleNamespace(key="bilby", display="Bilby")


class FakeStore:
    def __init__(self):
        self.rows, self.marks, self.add_flags = [], [], []

    def add(self, channel, sender, kind, to, recipient, text, flags=0):
        self.rows.append((to, recipient, text))
        self.add_flags.append(flags)
        return len(self.rows)

    def mark(self, mid, state, note=None, flags=0, only_from=None):
        self.marks.append((mid, state, note, flags))


class FakeTeam:
    product = "codeteam"
    manifest = "/nonexistent/teams/codeteam.toml"

    def __init__(self):
        self.t = SimpleNamespace(assistants={}, managed=lambda ch: False,
                                 m={"seats": {"orchestrator": "Orc-Codeteam"}})
        self.logged = []

    def sessions(self):
        return [ORC, KONG, BILBY]

    def is_user(self, to):
        return False

    def session(self, name):
        return {"Orc-Codeteam": ORC, "orc": ORC, "Kong": KONG, "kong": KONG, "Bilby": BILBY}.get(name)

    def resolve_recipient(self, to, channel):
        return self.session(to) or ORC

    def mirror_to_channel_log(self, channel, sender, kind, to, text):
        self.logged.append((kind, to, text))


def say_env(session=None, manifest=None):
    env = {k: v for k, v in os.environ.items() if k not in ("CODETEAM_SESSION", "CODETEAM_MANIFEST")}
    if session is not None:
        env["CODETEAM_SESSION"] = session
    if manifest is not None:
        env["CODETEAM_MANIFEST"] = manifest
    return patch.dict(os.environ, env, clear=True)


def say(to, kind="NOTE", text="hello", sender="Orc-Codeteam"):
    team, rt = FakeTeam(), SimpleNamespace(store=FakeStore(), herdr=SimpleNamespace(notify=lambda *a: None))
    with say_env(), tempfile.TemporaryDirectory() as d, \
            patch.object(cli.constants, "CREATOR_INBOX", Path(d) / "creator-inbox.log"):
        cli.cmd_say(team, rt, SimpleNamespace(type=kind, text=[text], channel="general", sender=sender, to=to))
        inbox = (Path(d) / "creator-inbox.log").read_text().splitlines() if (Path(d) / "creator-inbox.log").exists() else []
    return team, rt.store, inbox


@pytest.mark.parametrize("to, kind, text, sender, rows, logged, inbox_count, mark", [
    pytest.param("creator", "NOTE", "hello", "Orc-Codeteam", [("creator", "codeteam", "hello")],
                 [("NOTE", "creator", "hello")], 1, None, id="creator"),
    pytest.param("creator,Kong", "NOTE", "hello", "Orc-Codeteam",
                 [("creator", "codeteam", "hello"), ("creator,Kong", "kong", "hello")], None, 1, None,
                 id="creator-and-session"),
    pytest.param("codeteam", "ANSWER", "idle: nothing open", "Orc-Codeteam",
                 [("codeteam", "codeteam", "idle: nothing open")], None, 0, "for codeteam; no session",
                 id="answer-codeteam"),
    pytest.param("creator", "ANSWER", "#4371: confirmed", "Orc-Codeteam",
                 [("creator", "codeteam", "#4371: confirmed")], None, 1, None, id="answer-creator"),
    pytest.param("Orc-Codeteam-jj", "NOTE", "hello", "Kong", [("Orc-Codeteam-jj", "orc", "hello")],
                 None, None, None, id="other-sender-fallback"),
])
def test_cmd_say_delivery(to, kind, text, sender, rows, logged, inbox_count, mark):
    team, store, inbox = say(to, kind=kind, text=text, sender=sender)
    assert store.rows == rows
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
    with say_env():
        cli.cmd_say(team, rt, args)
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
    manifest.write_text('product = "other"\n')
    if symlink:
        manifest = tmp_path / "team-jin" / "jin.toml"
        manifest.parent.mkdir()
        manifest.write_text('product = "jin"\n')
        (tmp_path / "jin-team.toml").symlink_to(manifest)
    team.t.assistants = {"external": object()}
    team.t.links = ["other"]
    team.t.assistant_links = lambda sender: []
    team.t.assistant_channel = lambda name: name
    team.t.link_channel = lambda name: name
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel, sender="Orc-Codeteam",
                           to=to, no_wake=no_wake)
    with say_env(), patch.object(v1, "post", return_value="") as post, \
            patch("subprocess.run", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")) as run:
        if refused:
            with pytest.raises(SystemExit) as exc:
                cli.cmd_say(team, rt, args)
            assert "--no-wake" in str(exc.value)
            post.assert_not_called()
        else:
            error = None
            try:
                cli.cmd_say(team, rt, args)
            except SystemExit as exc:
                error = exc
            assert error is None
            assert team.logged == [("NOTE", to, "hello")]
            argv = run.call_args.args[0]
            assert argv[:2] == [str(CODETEAM2), "say"]
            assert argv[2] == str(manifest.resolve())
            assert ("--no-wake" in argv) == no_wake
            if symlink:
                assert store.marks[-1][2] == "forwarded to jin"
            if no_wake:
                assert argv.index("--no-wake") > 2


@pytest.mark.parametrize("kind", ["RULING", "ruling"])
def test_cmd_say_refuses_ruling(kind):
    # No team and no store: the refusal comes before either is touched, so a type that got past it fails here.
    with pytest.raises(SystemExit) as exc:
        cli.cmd_say(None, None, SimpleNamespace(type=kind, text=["hello"], channel="general",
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
        with say_env(), self.assertRaises(SystemExit):
            cli.cmd_say(team, rt, SimpleNamespace(type="NOTE", text=["x"], channel="general", sender="Orc-Codeteam",
                                                  to="Kong,Orc-Codeteam-jj"))
        self.assertEqual((rt.store.rows, team.logged), ([], []))

@pytest.mark.parametrize(
    "session,manifest,sender,to,got,expect",    # got: the session the message is stored for; None: nothing sent
    [
        pytest.param("kong", None, "Kong", "Orc-Codeteam", "orc", None, id="match-sends"),
        pytest.param("kong", None, "Orc-Codeteam", "Kong", None,
                     "codeteam2 say /nonexistent/teams/codeteam.toml general Kong NOTE Kong hello",
                     id="mismatch-refused"),
        pytest.param(None, None, "Orc-Codeteam", "Kong", "kong", None, id="unset-sends"),
        pytest.param("foo", None, "Nagatha", "Kong", None, "CODETEAM_SESSION=foo", id="unknown-session-refused"),
        pytest.param("kong", None, "codeteam", "Kong", "kong", None, id="codeteam-sends"),     # tools post as codeteam
        # Another team's orc saying on this team's manifest is judged in its own team, where orc is Orc-Other.
        pytest.param("orc", "/x/teams/other.toml", "Orc-Other", "Kong", "kong", None, id="other-team-sends"),
        pytest.param("orc", "/x/teams/other.toml", "Kong", "Orc-Codeteam", None,
                     "codeteam2 say /nonexistent/teams/codeteam.toml general Orc-Other NOTE Orc-Codeteam hello",
                     id="other-team-mismatch-refused"),
        # CODETEAM_MANIFEST is expanded where it is read (order loop-home-neutral point 1); HOME is /h below.
        pytest.param("foo", "~/t.toml", "Nagatha", "Kong", None, "names no session of team /h/t.toml;",
                     id="tilde-manifest-expanded"),
    ],
)
def test_say_sender_is_session(monkeypatch, session, manifest, sender, to, got, expect):
    monkeypatch.setenv("HOME", "/h")
    team, rt = FakeTeam(), SimpleNamespace(store=FakeStore(), herdr=SimpleNamespace(notify=lambda *a: None))
    orc = SimpleNamespace(key="orc", display="Orc-Other")
    own, loaded = SimpleNamespace(session={"orc": orc, "Orc-Other": orc}.get), []   # loaded: manifests Team got
    with say_env(session, manifest), \
            patch("codeteam2.sender_refusal.Team", lambda m: (loaded.append(m), own)[1]), \
            (pytest.raises(SystemExit) if expect else nullcontext()) as exc:
        cli.cmd_say(team, rt, SimpleNamespace(type="NOTE", text=["hello"], channel="general", sender=sender, to=to))
    if expect:
        assert exc.value.code not in (None, 0)
        assert expect in str(exc.value.code)
    assert rt.store.rows == ([(to, got, "hello")] if got else [])
    assert team.logged == ([("NOTE", to, "hello")] if got else [])
    assert loaded == ([manifest] if manifest else [])


if __name__ == "__main__":
    unittest.main()
