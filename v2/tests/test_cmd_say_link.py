# codechi:test rit
from dan.testing.commands import SayStore as FakeStore, SayTeam as FakeTeam, commands
from dan.cli.cmd_say import cmd_say
from dan.model.process import Result
from dan.testing import scheduler as loop
import re
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.team.constants import CODETEAM2


@pytest.mark.parametrize("name,links,filename,contents,recipient,no_wake,returncode,outcome,sender,assistant,hint", [
    pytest.param("other", ["other"], "other.toml", 'product = "other"\n', "orc", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="team-by-filename"),
    pytest.param("jin", ["jin"], "ccjin.toml", 'product = "JIN"\n', "orc", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="team-by-product"),
    pytest.param("jin", ["jin"], "jin-team.toml", 'product = "jin"\n', "orc", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="team-symlink-resolved"),
    pytest.param("backporter", ["backporter"], "moot.toml",
                 'product = "moot"\n[[assistants]]\nname = "Backporter"\n', "Backporter", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="assistant-of-other-team"),
    pytest.param("missing", ["missing"], None, None, None, False, 0, "refused", "Orc-Codeteam", False, "<its orchestrator>", id="no-manifest-refused"),
    pytest.param("other", [], "other.toml", 'product = "other"\n[seats]\norchestrator = "Boss"\n', None, False, 0, "refused", "Orc-Codeteam", False, "Boss",
                 id="not-a-link-refused"),
    pytest.param("other", ["other"], "other.toml", 'product = "other"\n', "orc", False, 1, "failed", "Orc-Codeteam", False, None,
                 id="forward-failed"),
    pytest.param("other", ["other"], "other.toml", 'product = "other"\n', "orc", True, 0, "sent", "Orc-Codeteam", False, None,
                 id="team-no-wake"),
    pytest.param("jin", ["jin"], "teams/jin-team.toml", 'product = "jin"\n', "orc", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="checkout-team"),
    pytest.param("backporter", ["backporter"], "teams/moot.toml",
                 'product = "moot"\n[[assistants]]\nname = "Backporter"\n', "Backporter", False, 0, "sent", "Orc-Codeteam", False, None,
                 id="checkout-assistant"),
    pytest.param("backporter", ["backporter"], "z-linked.toml",
                 'product = "moot"\n[[assistants]]\nname = "Backporter"\nlinks = ["CoDeTeAm"]\n',
                 "Backporter", False, 0, "sent", "Orc-Codeteam", False, None, id="assistant-linked-preferred"),
    pytest.param("backporter", ["backporter"], "a-unlinked.toml",
                 'product = "moot"\n[[assistants]]\nname = "Backporter"\n',
                 "Backporter", False, 0, "sent", "Orc-Codeteam", False, None, id="assistant-sorted-first"),
    pytest.param("other", [], "other.toml", 'product = "other"\n', "orc", False, 0, "sent", "Kong", True, None,
                 id="assistant-link"),
    pytest.param("other", [], "other.toml", 'product = "other"\n', "orc", False, 0, "sent", "kong", True, None,
                 id="assistant-link-lowercase-sender"),
    pytest.param("other", [], "other.toml", 'product = "other"\n', "orc", True, 0, "sent", "Kong", True, None,
                 id="assistant-link-no-wake"),
    pytest.param("other", [], None, None, None, False, 0, "refused", "Kong", True, "<its orchestrator>",
                 id="assistant-link-no-manifest-refused"),
])
def test_cmd_say_link(tmp_path, no_live_teams, name, links, filename, contents, recipient, no_wake, returncode, outcome,
                      sender, assistant, hint):
    team, store = FakeTeam(), FakeStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.t.links = links
    team.t.assistant_links = lambda name: ["other"] if assistant and name == "Kong" else []
    team.t.assistant_channel = lambda channel: channel
    team.t.assistant_link_channel = lambda display, link: tmp_path / "links" / f"{display}--{link}.log"
    team.t.link_channel = lambda link: tmp_path / "links" / f"{link}.log"
    if filename == "jin-team.toml":
        target = tmp_path / "team-jin" / "jin.toml"
        loop.files.ensure_folder(target.parent)
        loop.files.write_text(target, contents)
        loop.files.symlink(tmp_path / filename, target)
    elif filename:
        if filename.startswith("teams/"):
            loop.files.ensure_folder(no_live_teams)
        loop.files.write_text(tmp_path / filename, contents)
    if filename == "teams/moot.toml":
        loop.files.write_text(tmp_path / "codeteam.toml",
            'product = "codeteam"\n[[assistants]]\nname = "Backporter"\n')
    if filename == "z-linked.toml":
        loop.files.write_text(tmp_path / "a-unlinked.toml",
            'product = "other"\n[[assistants]]\nname = "Backporter"\n')
    elif filename == "a-unlinked.toml":
        loop.files.write_text(tmp_path / "z-unlinked.toml",
            'product = "other"\n[[assistants]]\nname = "Backporter"\n')
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=f"link:{name}",
                           sender=sender, to="Kong", no_wake=no_wake)
    result = Result(returncode, stderr=b"boom" if returncode else b"")
    ports = commands()
    with patch.object(loop.machine.proc, "run", return_value=result) as run:
        error = None
        try:
            cmd_say(ports, team, rt, args)
        except SystemExit as exc:
            error = exc

    if outcome == "refused":
        assert error is not None and error.code not in (None, 0)
        assert f'codeteam2 say <its manifest> general {sender} NOTE {hint} "hello"' in str(error.code)
        assert store.deliveries == []
        assert store.marks == []
        run.assert_not_called()
        if assistant:
            assert not loop.files.exists(tmp_path / "links" / "Kong--other.log")
    else:
        assert (error is None) == (outcome == "sent")
        if error is not None:
            assert error.code not in (None, 0)
        expected_path = target if filename == "jin-team.toml" else tmp_path / filename
        argv = [str(CODETEAM2), "say", str(expected_path)]
        argv += ["--no-wake"] if no_wake else []
        argv += ["general", sender, "NOTE", recipient, "[from team codeteam] hello"]
        assert run.call_count == 1
        assert run.call_args.args[0] == argv
        assert store.deliveries == [("Kong", "codeteam", "hello")]
        assert len(store.marks) == 1
        mid, state, note, _ = store.marks[0]
        assert (mid, state) == (1, "delivered")
        if outcome == "failed":
            assert note.startswith(f"forward to {expected_path.stem} failed")
        else:
            assert note == f"forwarded to {expected_path.stem}"
            if assistant:
                log = tmp_path / "links" / "Kong--other.log"
                content = loop.files.read_text(log) if loop.files.exists(log) else ""
                assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d \| " + re.escape(sender)
                                    + r" \| NOTE Kong \| hello\n", content)
    ports.post.assert_not_called()


@pytest.mark.parametrize("channel,assistant_links", [
    pytest.param("external", [], id="external-channel"),
])
def test_cmd_say_link_v1_post(tmp_path, channel, assistant_links):
    team, store = FakeTeam(), FakeStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.t.assistants = {"external": object()}
    team.t.assistant_links = lambda sender: assistant_links
    team.t.assistant_channel = lambda name: "assistant-channel"
    team.t.assistant_link_channel = lambda sender, name: "assistant-channel"
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel,
                           sender="Orc-Codeteam", to="Kong", no_wake=False)
    ports = commands()
    with patch.object(loop.machine.proc, "run") as run:
        cmd_say(ports, team, rt, args)
    ports.post.assert_called_once_with(team.t, "assistant-channel", "Orc-Codeteam", "NOTE", "Kong", "hello")
    run.assert_not_called()
