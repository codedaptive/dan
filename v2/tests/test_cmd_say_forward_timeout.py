# codechi:test zit
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.cli.cmd_say import cmd_say
from dan.model.process import Result
from dan.testing import scheduler as loop
from dan.testing.commands import SayStore, SayTeam, commands


@pytest.mark.parametrize("cfg,timeout", [
    pytest.param({}, 15, id="absent"),
    pytest.param({"forward_timeout_s": 40}, 40, id="set-value"),
    pytest.param({"forward_timeout_s": "soon"}, None, id="bad-value"),
])
def test_cmd_say_forward_timeout(tmp_path, no_live_teams, cfg, timeout):
    team, store = SayTeam(), SayStore()
    team.manifest = str(tmp_path / "codeteam.toml")
    team.cfg = cfg
    loop.files.write_text(tmp_path / "other.toml", 'product = "other"\n')
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *args: None))
    ports = commands(env={"HOME": str(tmp_path)})
    args = SimpleNamespace(type="NOTE", text=["hello"], channel="general", sender="Orc-Codeteam", to="Orc-Other")
    with patch.object(loop.machine.proc, "run", side_effect=[Result(0)]) as run:
        if timeout is None:
            with pytest.raises(ValueError):
                cmd_say(ports, team, rt, args)
            assert run.call_count == 0
            assert not store.rows
        else:
            cmd_say(ports, team, rt, args)
            assert run.call_args.kwargs["timeout"] == timeout
