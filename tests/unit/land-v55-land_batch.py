"""G6 batch landing persists progress and continues after conflicts."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_land_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path / "team", root=tmp_path, repo=tmp_path / "repo", integration="integration", m={"base": "main"}, c=lambda key, default: default, notify=Mock())
    for z in ["app", "lib", "bad", "locked"]:
        (tmp_path / "zwt" / z).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "lib", "bad", "locked"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, z: {"app": "A", "lib": "B", "bad": "C", "locked": "D"}[z])
    def land(team, change, change_id, zone):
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
    folder, rec = cl.land_batch(team, ["A", "B"])
    assert folder == Path("/integration")
    assert saves == [
        (team.dir / cl.LANDING_FILE, {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1",
                                     "base": "BASE", "changed": ["a.py", "shared.py"], "time": "TIME"}),
        (team.dir / cl.LANDING_FILE, {"batch": [
            {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "changed": ["a.py", "shared.py"]},
            {"change_id": "B", "commit": "CB", "zone": "lib", "position": "P2", "changed": ["shared.py", "b.py"]}],
            "position": "P2", "base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "time": "TIME"})]
    assert cl.land_under_zit_lock.call_args_list == [
        call(team, "A", "A", "app"), call(team, "B", "B", "lib")]
    assert rec["changed"] == ["final.py"]
    cl.landing_list.assert_called_once_with(team, folder, "BASE", "P2")
    assert [c.args[1] for c in cl.record_positions.call_args_list] == [{"refs/heads/integration": "P1"}, {"refs/heads/integration": "P2"}]


def test_conflict_lets_the_rest_go_on(setup):
    team, saves = setup
    folder, rec = cl.land_batch(team, ["C", "A"])
    assert [c.args[1] for c in cl.land_under_zit_lock.call_args_list] == ["C", "A"]
    assert folder == Path("/integration")
    assert rec == {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
                   "changed": ["final.py"], "time": "TIME"}
    assert saves == [(team.dir / cl.LANDING_FILE, {
        "change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
        "changed": ["a.py", "shared.py"], "time": "TIME"})]
    assert cl.refuse_conflicted_landing.call_count == 1
    assert cl.refuse_conflicted_landing.call_args.kwargs["go_on"] is True


@pytest.mark.parametrize("case", ["landed", "skipped", "conflict"])
def test_land_batch_named_set(setup, monkeypatch, capsys, case):
    team, _ = setup
    team.dir.mkdir()
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"pair": {
        "members": [{"zone": "app", "wo": "wa"}, {"zone": "lib", "wo": "wb"},
                    {"zone": "locked", "wo": "wd"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))

    def land(team, change, change_id, zone):
        if change == "B" and case == "skipped":
            raise SystemExit(5)
        if change == "B" and case == "conflict":
            return Path("/integration"), "CB", SimpleNamespace(landed=False, resolved=[], conflicts=["x"])
        return Path("/integration"), "C" + change, SimpleNamespace(landed=True, position="P" + change, resolved=[])

    cl.land_under_zit_lock.side_effect = land
    monkeypatch.setattr(cl, "reset_onto", Mock(return_value="BASE"))
    try:
        _, rec = cl.land_batch(team, ["A", "C", "B", "D"], [],
                               {"A": "app", "B": "lib", "C": "bad", "D": "locked"})
    except SystemExit as exc:
        pytest.fail(f"land batch exited {exc.code}")
    if case == "landed":
        assert [(m["change_id"], m.get("v55_set")) for m in rec["batch"]] == [
            ("A", "pair"), ("C", None), ("B", "pair"), ("D", "pair")]
    else:
        assert rec["change_id"] == "C"
        assert [c.args[1] for c in cl.land_under_zit_lock.call_args_list] == ["A", "C", "B", "C"]
        cl.reset_onto.assert_called_once_with(team, Path("/integration"), "BASE")
        assert {"refs/heads/integration": "BASE"} in [c.args[1] for c in cl.record_positions.call_args_list]
        output = capsys.readouterr().out
        assert "A" in output and "D" in output
        if case == "conflict":
            assert cl.refuse_conflicted_landing.call_args.args[1] == "B"
        else:
            assert "B" in output


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
