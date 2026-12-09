"""G6 batch landing persists progress and continues after conflicts."""
import copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_land_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path / "team", root=tmp_path, repo=tmp_path / "repo", integration="integration", m={"base": "main"}, c=lambda key, default: default)
    for z in ["app", "lib", "bad", "locked"]:
        (tmp_path / "zwt" / z).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "lib", "bad", "locked"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, z, cfg: {"app": "A", "lib": "B", "bad": "C", "locked": "D"}[z])
    def land(team, change, change_id, zone, cfg):
        if change == "D":
            raise SystemExit(3)
        if change == "C":
            return Path("/integration"), "CC", SimpleNamespace(landed=False, resolved=[], conflicts=["x.py"])
        return Path("/integration"), "C" + change, SimpleNamespace(landed=True, position={"A": "P1", "B": "P2"}[change], resolved=[])
    monkeypatch.setattr(cl, "land_under_zit_lock", Mock(side_effect=land))
    monkeypatch.setattr(cl, "refuse_conflicted_landing", Mock())
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=["final.py"]))
    monkeypatch.setattr(cl, "out", Mock(side_effect=lambda *args, **kwargs: "a.py\nshared.py\n" if "CA" in str(args) else "shared.py\nb.py\n"))
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(stdout="a.py\n", returncode=0)))
    monkeypatch.setattr(cl, "now", lambda: "TIME")
    saves = []
    monkeypatch.setattr(cl, "save_record", lambda path, rec: saves.append((path, copy.deepcopy(rec))))
    return team, saves


def test_landed_members_write_progressive_single_and_batch_records(setup):
    team, saves = setup
    folder, rec = cl.land_batch(team, ["A", "B"], Path("/cfg"))
    assert folder == Path("/integration")
    assert saves == [
        (team.dir / cl.LANDING_FILE, {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1",
                                     "base": "BASE", "changed": ["a.py", "shared.py"], "time": "TIME"}),
        (team.dir / cl.LANDING_FILE, {"batch": [
            {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "changed": ["a.py", "shared.py"]},
            {"change_id": "B", "commit": "CB", "zone": "lib", "position": "P2", "changed": ["shared.py", "b.py"]}],
            "position": "P2", "base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "time": "TIME"})]
    assert cl.land_under_zit_lock.call_args_list == [
        call(team, "A", "A", "app", Path("/cfg")), call(team, "B", "B", "lib", Path("/cfg"))]
    assert rec["changed"] == ["final.py"]
    cl.landing_list.assert_called_once_with(team, folder, "BASE", "P2")
    assert [c.args[1] for c in cl.record_positions.call_args_list] == [{"refs/heads/integration": "P1"}, {"refs/heads/integration": "P2"}]


def test_conflict_lets_the_rest_go_on(setup):
    team, saves = setup
    folder, rec = cl.land_batch(team, ["C", "A"], Path("/cfg"))
    assert [c.args[1] for c in cl.land_under_zit_lock.call_args_list] == ["C", "A"]
    assert folder == Path("/integration")
    assert rec == {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
                   "changed": ["final.py"], "time": "TIME"}
    assert saves == [(team.dir / cl.LANDING_FILE, {
        "change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
        "changed": ["a.py", "shared.py"], "time": "TIME"})]
    assert cl.refuse_conflicted_landing.call_count == 1
    assert cl.refuse_conflicted_landing.call_args.kwargs["go_on"] is True


@pytest.mark.parametrize("outcome,changes,expected_calls,expected_members", [
    ("skipped", ["A", "B", "C"], ["A", "B", "C", "A"], [("A", "P1R")]),
    ("conflicted", ["A", "B", "C"], ["A", "B", "C", "A"], [("A", "P1R")]),
    ("skipped", ["B", "F", "C", "E", "D"], ["B", "F", "C", "D"], [("D", "P3")]),
], ids=["skipped-after-non-set", "conflicted-after-non-set", "skipped-no-non-set"])
def test_ccwuji_set_back_out_and_reland(setup, monkeypatch, capsys, outcome, changes, expected_calls, expected_members):
    team, saves = setup
    team.dir.mkdir()
    (team.dir / cl.LANDING_FILE).touch()
    team.notify = Mock()
    zones = {"A": "app", "B": "lib", "C": "bad", "D": "locked", "E": "extra", "F": "other"}
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl, "zone_set", lambda team, zone: {"name": "S"} if zone in {"lib", "bad", "extra", "other"} else None)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE", "refs/heads/integration": "BASE"}))
    attempts = []

    def land(team, change, change_id, zone, cfg):
        attempts.append(change)
        if change == "C":
            if outcome == "skipped":
                raise SystemExit(3)
            return Path("/integration"), "CC", SimpleNamespace(landed=False, resolved=[], conflicts=["x.py"])
        position = "P1R" if change == "A" and attempts.count("A") == 2 else {"A": "P1", "B": "P2", "F": "PF", "D": "P3"}[change]
        return Path("/integration"), "C" + change, SimpleNamespace(landed=True, position=position, resolved=[])

    def reset(team, folder, origin, cfg):
        assert origin == "BASE", "ccwuji back-out only accepts the batch base"
        return "BASE"

    monkeypatch.setattr(cl, "land_under_zit_lock", Mock(side_effect=land))
    monkeypatch.setattr(cl, "reset_onto", Mock(side_effect=reset))
    conflicted = []
    folder, rec = cl.land_batch(team, changes, Path("/cfg"), conflicted=conflicted, zones=zones)
    assert folder == Path("/integration")
    cl.reset_onto.assert_called_once_with(team, folder, "BASE", Path("/cfg"))
    assert attempts == expected_calls
    assert [(member["change_id"], member["position"]) for member in rec.get("batch", [rec])] == expected_members
    assert rec["base"] == "BASE"
    assert call(team, {"refs/heads/integration": "BASE"}, "land-change") in cl.record_positions.call_args_list
    assert conflicted == (["C"] if outcome == "conflicted" else [])
    if outcome == "conflicted":
        team.notify.assert_called_once()
        assert team.notify.call_args.args[:2] == ("Coord-lib", "REQUEST")
        assert "B comes back with its set S" in team.notify.call_args.args[2]
    else:
        team.notify.assert_not_called()
        output = capsys.readouterr().out
        assert "skipped set S" in output
        assert "B comes off with set S" in output
        if "E" in changes:
            assert "held E" in output


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
