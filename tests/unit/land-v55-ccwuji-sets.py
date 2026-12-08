"""Landing-set behaviour under Wuji history."""
import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_ccwuji_sets")
WAIT = "landing sets on ccwuji come with wave B, after the switch"
MEMBERS = [{"zone": "A", "wo": "wo1"}, {"zone": "B", "wo": "wo2"}]


@pytest.fixture
def team(tmp_path, monkeypatch):
    (tmp_path / "land").mkdir()
    team = setup.FakeTeam(cl, tmp_path / "land")
    team.root = tmp_path
    team.repo = tmp_path
    team.integration = "integration"
    team.v55 = True
    team.zones = {"A": ["a"], "B": ["b"]}
    team.m = {}
    team.c = lambda key, default: default
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "STATE_FOLDER", {"jj": ".jj", "ccwuji": ".git"})
    return team


@pytest.mark.parametrize("action,existing,live,code", [
    ("name", False, False, 2),
    ("name", True, False, 2),
    ("end", True, True, 2),
    ("end", True, False, None),
], ids=["name-absent", "name-existing", "end-live", "end-no-live"])
def test_cmd_set(team, capsys, action, existing, live, code):
    path = team.dir / cl.SETS_FILE
    original = json.dumps({"bundle": {"members": MEMBERS, "named": "then", "g4": {}}})
    if existing:
        path.write_text(original)
    if live:
        team.save_wo({"wo": "wo1", "zone": "A", "workspace": "wo1"})
    args = SimpleNamespace(name="bundle", end=action == "end",
                           members=[] if action == "end" else ["A:wo1", "B:wo2"])
    exit_code = None
    try:
        cl.cmd_set(team, args)
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr()
    assert exit_code == code
    if code == 2:
        assert WAIT in output.err
        assert path.read_text() == original if existing else not path.exists()
    else:
        assert "set bundle: ended" in output.out
        assert "bundle" not in json.loads(path.read_text())


@pytest.mark.parametrize("zone,code", [("A", 2), ("C", None)], ids=["held", "free"])
def test_zone_set(team, capsys, zone, code):
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": MEMBERS}}))
    exit_code, result = None, None
    try:
        result = cl.zone_set(team, zone)
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == code
    if code == 2:
        assert WAIT in capsys.readouterr().err
    else:
        assert result is None


def test_cmd_join(team, monkeypatch, capsys):
    (team.repo / ".git").mkdir()
    team.save_wo({"wo": "wo1", "zone": "A", "workspace": "wo1", "v55_set": "bundle",
                  "tree": str(team.root / "missing"), "bookmark": "zone/A", "partners": ["B"],
                  "merge_parents": ["base", "partner"]})
    jj = Mock(side_effect=SystemExit(99))
    log = Mock(side_effect=SystemExit(99))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    monkeypatch.setattr(cl.codeteam_jj, "_log", log)
    exit_code = None
    try:
        cl.cmd_join(team, SimpleNamespace(wo="wo1"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == 2
    assert WAIT in capsys.readouterr().err
    jj.assert_not_called()
    log.assert_not_called()


def test_set_join(team, tmp_path, monkeypatch, capsys):
    rec = {"wo": "wo1", "zone": "A", "v55_set": "bundle", "partners": ["B"],
           "merge_parents": ["base", "partner"], "bookmark": "zone/A", "tree": str(tmp_path / "request")}
    jj = Mock(side_effect=SystemExit(99))
    log = Mock(side_effect=SystemExit(99))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    monkeypatch.setattr(cl.codeteam_jj, "_log", log)

    with pytest.raises(SystemExit) as exc:
        cl.set_join(team, rec, tmp_path / "config.toml")

    assert exc.value.code == 2
    assert WAIT in capsys.readouterr().err
    jj.assert_not_called()
    log.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
