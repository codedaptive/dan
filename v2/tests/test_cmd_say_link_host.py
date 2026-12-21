# codechi:test zut
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.cli.cmd_say import cmd_say
from dan.model.process import Result
from dan.team.constants import CODETEAM2
from dan.testing import scheduler as loop
from dan.testing.commands import SayStore as FakeStore, SayTeam as FakeTeam, commands


@pytest.mark.parametrize("stem,present,stdout,note", [
    pytest.param("jin", False, b"2026-12-20 14:33 | queued for alpha | general Orc-Codeteam NOTE orc\n",
                 "queued for alpha", id="dangling-link-found-and-queued"),
    pytest.param("jin", True, b"2026-12-20 14:33 | #7 | general Orc-Codeteam NOTE orc\n",
                 "forwarded to jin", id="this-machine-unchanged"),
    pytest.param("moot", False, b"", None, id="dangling-other-stem-refused"),
])
def test_cmd_say_link_host(tmp_path, no_live_teams, capsys, stem, present, stdout, note):
    team, store = FakeTeam(), FakeStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.t.links = ["jin"]
    team.t.assistant_links = lambda name: []
    team.t.link_channel = lambda link: tmp_path / "links" / f"{link}.log"
    target = tmp_path / "elsewhere" / f"team-{stem}" / "team" / "manifest" / f"{stem}.toml"
    loop.files.ensure_folder(no_live_teams)
    if present:
        loop.files.ensure_folder(target.parent)
        loop.files.write_text(target, 'product = "jin"\n')
    loop.files.symlink(no_live_teams / "jin-team.toml", target)
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    args = SimpleNamespace(type="NOTE", text=["hello"], channel="link:jin",
                           sender="Orc-Codeteam", to="orc", no_wake=False)
    with patch.object(loop.machine.proc, "run", return_value=Result(0, stdout=stdout, stderr=b"")) as run:
        if note is None:
            with pytest.raises(SystemExit, match="no manifest.*nothing was sent"):
                cmd_say(commands(), team, rt, args)
            run.assert_not_called()
            assert store.marks == []
            return
        cmd_say(commands(), team, rt, args)
        assert run.call_count == 1
        assert run.call_args.args[0] == [str(CODETEAM2), "say", str(target), "general", "Orc-Codeteam",
                                         "NOTE", "orc", "[from team codeteam] hello"]
    assert store.marks == [(1, "delivered", note, 0)]
    assert ("queued for alpha" in capsys.readouterr().out) == (note == "queued for alpha")
