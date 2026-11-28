"""Landing sets capture the recorded squash of each member zone."""
import importlib
import json
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_set_squashed")


@pytest.mark.parametrize("record,withdrawn,expected", [
    ("bbbbchange\n", False, {"A": "aaaachange", "B": "bbbbchange"}),
    (None, False, {"A": "aaaachange"}),
    (" \n\t", False, {"A": "aaaachange"}),
    (None, True, {"A": "aaaachange"}),
], ids=["recorded", "missing", "blank", "withdrawn"])
def test_cmd_set(tmp_path, monkeypatch, capsys, record, withdrawn, expected):
    (tmp_path / "land").mkdir()
    team = setup.FakeTeam(cl, tmp_path / "land")
    team.root = team.repo = tmp_path
    team.integration = "integration"
    team.v55 = True
    team.zones = {"A": ["a"], "B": ["b"]}
    team.m = {}
    team.c = lambda key, default: default
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "jj")
    state = tmp_path / ".jj"
    state.mkdir()
    (state / "codeteam-squash-zone%2FA").write_text("aaaachange\n")
    if record is not None:
        (state / "codeteam-squash-zone%2FB").write_text(record)
    if withdrawn:
        (state / "codeteam-carried-zone%2FB").write_text("oldchange oldcommit\n")

    cl.cmd_set(team, SimpleNamespace(name="S", end=False, members=["A:wo1", "B:wo2"]))

    assert capsys.readouterr().out == "set S: A:wo1 B:wo2\n"
    assert json.loads((team.dir / cl.SETS_FILE).read_text())["S"]["squashed"] == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
