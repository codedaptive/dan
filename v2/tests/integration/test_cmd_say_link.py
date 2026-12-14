import re
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from test_say import FakeStore, FakeTeam, no_live_teams, say_env  # noqa: F401
from codeteam2 import cli
from dan.team.constants import CODETEAM2
from codeteam2.program import v1
from conftest import integration_module

pytestmark = integration_module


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
        target.parent.mkdir()
        target.write_text(contents)
        (tmp_path / filename).symlink_to(target)
    elif filename:
        if filename.startswith("teams/"):
            no_live_teams.mkdir()
        (tmp_path / filename).write_text(contents)
    if filename == "teams/moot.toml":
        (tmp_path / "codeteam.toml").write_text(
            'product = "codeteam"\n[[assistants]]\nname = "Backporter"\n')
    if filename == "z-linked.toml":
        (tmp_path / "a-unlinked.toml").write_text(
            'product = "other"\n[[assistants]]\nname = "Backporter"\n')
    elif filename == "a-unlinked.toml":
        (tmp_path / "z-unlinked.toml").write_text(
            'product = "other"\n[[assistants]]\nname = "Backporter"\n')
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=f"link:{name}",
                           sender=sender, to="Kong", no_wake=no_wake)
    result = SimpleNamespace(returncode=returncode, stdout="", stderr="boom" if returncode else "")
    with say_env(), patch.object(v1, "post", return_value="") as post, \
            patch("subprocess.run", return_value=result) as run:
        error = None
        try:
            cli.cmd_say(team, rt, args)
        except SystemExit as exc:
            error = exc

    if outcome == "refused":
        assert error is not None and error.code not in (None, 0)
        assert f'codeteam2 say <its manifest> general {sender} NOTE {hint} "hello"' in str(error.code)
        assert store.rows == []
        assert store.marks == []
        run.assert_not_called()
        if assistant:
            assert not (tmp_path / "links" / "Kong--other.log").exists()
    else:
        assert (error is None) == (outcome == "sent")
        if error is not None:
            assert error.code not in (None, 0)
        argv = [str(CODETEAM2), "say", str((tmp_path / filename).resolve())]
        argv += ["--no-wake"] if no_wake else []
        argv += ["general", sender, "NOTE", recipient, "[from team codeteam] hello"]
        assert run.call_count == 1
        assert run.call_args.args[0] == argv
        assert store.rows == [("Kong", "codeteam", "hello")]
        assert len(store.marks) == 1
        mid, state, note, _ = store.marks[0]
        assert (mid, state) == (1, "delivered")
        if outcome == "failed":
            assert note.startswith(f"forward to {(tmp_path / filename).resolve().stem} failed")
        else:
            assert note == f"forwarded to {(tmp_path / filename).resolve().stem}"
            if assistant:
                log = tmp_path / "links" / "Kong--other.log"
                content = log.read_text() if log.exists() else ""
                assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d \| " + re.escape(sender)
                                    + r" \| NOTE Kong \| hello\n", content)
    post.assert_not_called()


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
    with say_env(), patch.object(v1, "post", return_value="") as post, patch("subprocess.run") as run:
        cli.cmd_say(team, rt, args)
    post.assert_called_once_with(team.t, "assistant-channel", "Orc-Codeteam", "NOTE", "Kong", "hello")
    run.assert_not_called()
