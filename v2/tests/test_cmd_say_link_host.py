# codechi:test zut
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.cli.cmd_say import cmd_say
from dan.model.process import Result
from dan.team.constants import CODETEAM2
from dan.testing import scheduler as loop
from dan.testing.commands import SayStore as FakeStore, SayTeam as FakeTeam, commands


@pytest.mark.parametrize("stem,channel,to,destination,note,refusal", [
    pytest.param("jin", "link:jin", "orc", "alpha", "queued for alpha", None,
                 id="dangling-link-found-and-queued"),
    pytest.param("jin", "link:jin", "orc", None, None, "no manifest.*nothing was sent",
                 id="dangling-link-this-machine-refused"),
    pytest.param("jin", "general", "Orc-Jin", "alpha", "queued for alpha", None,
                 id="dangling-orc-found-and-queued"),
    pytest.param("jin", "general", "Orc-Jin", None, None, "no session named Orc-Jin.*nothing was sent",
                 id="dangling-orc-this-machine-refused"),
    pytest.param("moot", "link:jin", "orc", "alpha", None, "no manifest.*nothing was sent",
                 id="dangling-other-stem-refused"),
])
def test_cmd_say_link_host(tmp_path, no_live_teams, capsys, stem, channel, to, destination, note, refusal):
    team, store = FakeTeam(), FakeStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.t.links = ["jin"]
    team.t.assistant_links = lambda name: []
    team.t.link_channel = lambda link: tmp_path / "links" / f"{link}.log"
    target = tmp_path / "elsewhere" / f"team-{stem}" / "team" / "manifest" / f"{stem}.toml"
    loop.files.ensure_folder(no_live_teams)
    loop.files.symlink(no_live_teams / "jin-team.toml", target)
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel=channel,
                           sender="Orc-Codeteam", to=to, no_wake=False)
    ports = commands(destination=lambda path: destination if path == str(target) else None)
    stdout = b"2026-12-20 14:33 | queued for alpha | general Orc-Codeteam NOTE orc\n"
    with patch.object(loop.machine.proc, "run", return_value=Result(0, stdout=stdout, stderr=b"")) as run:
        if refusal:
            with pytest.raises(SystemExit, match=refusal):
                cmd_say(ports, team, rt, args)
            run.assert_not_called()
            assert store.rows == {}
            assert store.marks == []
            return
        cmd_say(ports, team, rt, args)
        assert run.call_count == 1
        assert run.call_args.args[0] == [str(CODETEAM2), "say", str(target), "general", "Orc-Codeteam",
                                         "NOTE", "orc", "[from team codeteam] hello"]
    assert store.deliveries == [(to, "ccdan", "hello")]
    assert store.marks == [(1, "delivered", note, 0)]
    assert "queued for alpha" in capsys.readouterr().out
