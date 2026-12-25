# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.cli.cmd_say import cmd_say
from dan.testing.commands import SayStore as FakeStore, SayTeam as FakeTeam, commands

pytestmark = pytest.mark.usefixtures("no_live_teams")


def test_cmd_say_report(tmp_path):
    dest = tmp_path / "design/Orc-Codeteam/ledger/reports/today.md"
    dest.parent.mkdir(parents=True)
    dest.write_text("first")
    team, store, output = FakeTeam(), FakeStore(), []
    team.manifest = str(tmp_path / "team.toml")
    team.data.root = tmp_path
    team.data.manifest["assistants"] = [{"name": "Orc-Codeteam", "agent": "director"}]
    env = {"CODETEAM_MANIFEST": team.manifest, "CODETEAM_SESSION": "Orc-Codeteam"}
    args = SimpleNamespace(type="REPORT", text=["# Report body"], channel="reports",
                           sender="Orc-Codeteam", to="today.md")
    with pytest.raises(SystemExit, match="^Cannot save Director report:"):
        cmd_say(commands(env=env, out=output.append), team, SimpleNamespace(store=store), args)
    assert dest.read_text() == "first"
    assert output == []
    assert store.rows == {}
