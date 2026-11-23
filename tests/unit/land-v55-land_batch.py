"""G6 batch landing persists progress, skips refused members and holds the members after a skip."""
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
    team = SimpleNamespace(dir=tmp_path / "team", root=tmp_path, repo=tmp_path / "repo", integration="integration", m={"base": "main"})
    team.dir.mkdir()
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
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE", "refs/heads/integration": "BEFORE"}))
    monkeypatch.setattr(cl.codeteam_jj, "reset_integration", Mock(return_value="RESET"))
    monkeypatch.setattr(cl, "landing_list", Mock(return_value=["final.py"]))
    monkeypatch.setattr(cl, "out", Mock(side_effect=lambda *args, **kwargs: "a.py\nshared.py\n" if "CA" in str(args) else "shared.py\nb.py\n"))
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(stdout="a.py\n", returncode=0)))
    monkeypatch.setattr(cl, "now", lambda: "TIME")
    saves = []
    def save(path, rec):
        saves.append((path, copy.deepcopy(rec)))
        path.write_text(json.dumps(rec))
    monkeypatch.setattr(cl, "save_record", save)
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


@pytest.mark.parametrize(
    "changes, attempted, landed, conflicted, in_set",
    [
        pytest.param(["D", "C", "A"], ["D"], False, False, False, id="skip holds the rest"),
        pytest.param(["A", "D", "B"], ["A", "D"], True, False, False, id="landed before a skip stays"),
        pytest.param(["C", "A"], ["C", "A"], True, True, False, id="conflict lets the rest go on"),
        pytest.param(["A", "D", "B"], ["A", "D"], False, False, True, id="held set waits whole"),
    ],
)
def test_skipped_members_hold_the_rest_but_conflicts_do_not(setup, monkeypatch, capsys, changes, attempted, landed, conflicted, in_set):
    team, saves = setup
    monkeypatch.setattr(cl, "zone_set", lambda team, zone: {"name": "S", "members": [{"zone": "app"}, {"zone": "lib"}]} if in_set and zone in ("app", "lib") else None)
    folder, rec = cl.land_batch(team, changes, Path("/cfg"))
    assert [c.args[1] for c in cl.land_under_zit_lock.call_args_list] == attempted
    if in_set:
        cl.codeteam_jj.reset_integration.assert_called_once_with(Path("/integration"), "integration", "BEFORE", config=Path("/cfg"))
        assert cl.record_positions.call_args == call(team, {"refs/heads/integration": "RESET"}, "land-change")
        assert not (team.dir / cl.LANDING_FILE).exists()
        assert "skipped set S: it waits whole for the next batch" in capsys.readouterr().out
        assert saves == [(team.dir / cl.LANDING_FILE, {
            "change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
            "changed": ["a.py", "shared.py"], "time": "TIME", "v55_set": "S"})]
    else:
        cl.codeteam_jj.reset_integration.assert_not_called()
    if landed:
        assert folder == Path("/integration")
        assert rec == {"change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
                       "changed": ["final.py"], "time": "TIME"}
        assert saves == [(team.dir / cl.LANDING_FILE, {
            "change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
            "changed": ["a.py", "shared.py"], "time": "TIME"})]
    else:
        assert (folder, rec) == (None, None)
        if not in_set:
            assert saves == []
    if conflicted:
        assert cl.refuse_conflicted_landing.call_count == 1
        assert cl.refuse_conflicted_landing.call_args.kwargs["go_on"] is True
    else:
        cl.refuse_conflicted_landing.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
