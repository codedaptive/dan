"""Ride-along mail does not make a session's CLI waiting count nonzero."""
import json
import time
from functools import partial

import pytest
from codeteam2 import cli
from codeteam2.program import open_team as Team
from codeteam2.store import Store

from conftest import FakeHerdr, integration_module

pytestmark = integration_module


@pytest.mark.parametrize("command,real_mail,expected", [
    ("watch", False, "nothing waiting for Coord-a"),
    ("status", False, "0"),
    ("watch", True, "1 message(s) waiting for Coord-a"),
    ("status", True, "1"),
], ids=["watch-ride-only", "status-ride-only", "watch-with-mail", "status-with-mail"])
def test_ride_along_waiting(tmp_path, monkeypatch, capsys, command, real_mail, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fake"\nrepo = {json.dumps(str(tmp_path))}\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team-root"))}\n'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {"a": {"workdir": str(tmp_path)}}}))
    team.update_state("a", {"state_since": time.time()})
    store = Store(team.dir / "messages.db", team.dir / "messages.log")
    ride_id = store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "PATROL", ride=True)
    if real_mail:
        store.add("general", "Orc", "NOTE", "Coord-a", "a", "hello")
    store.db.close()
    monkeypatch.setattr(cli, "Runtime", partial(cli.Runtime, herdr=FakeHerdr({})))

    args = [command, str(manifest)]
    if command == "watch":
        args.extend(["a", "--now"])
    cli.main(args)
    output = capsys.readouterr().out
    if command == "watch":
        assert expected in output
        if real_mail:
            assert f"#{ride_id} rides along with the next message" in output
    else:
        row = next(line.split() for line in output.splitlines() if line.split()[:1] == ["Coord-a"])
        assert row[3] == expected
