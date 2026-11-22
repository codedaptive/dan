"""Ride-along mail does not make a session's CLI waiting count nonzero."""
import json
import time

import pytest

from conftest import FakeHerdr, integration_module
from codeteam2.cli import main
from codeteam2.store import Store
from codeteam2.team import Team


pytestmark = integration_module


@pytest.mark.parametrize("command", ["watch", "status"])
def test_ride_alone_is_not_waiting(tmp_path, monkeypatch, capsys, command):
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fake"\nrepo = {json.dumps(str(tmp_path))}\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team-root"))}\n'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {"a": {"workdir": str(tmp_path)}}}))
    team.update_state("a", {"state_since": time.time()})
    store = Store(team.dir / "messages.db", team.dir / "messages.log")
    store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "PATROL", ride=True)
    store.db.close()
    monkeypatch.setattr("codeteam2.scheduler.runtime_init.Herdr", lambda _: FakeHerdr({}))

    args = [command, str(manifest)]
    if command == "watch":
        args.extend(["a", "--now"])
    main(args)
    output = capsys.readouterr().out
    if command == "watch":
        assert "nothing waiting for Coord-a" in output
    else:
        row = next(line.split() for line in output.splitlines() if line.split()[:1] == ["Coord-a"])
        assert row[3] == "0"
