"""G6 batch landing persists progress and skips refused members."""
import copy
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_land_batch", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path / "team", root=tmp_path, repo=tmp_path / "repo", integration="integration", m={"base": "main"})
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


def test_refused_and_conflicted_members_do_not_stop_the_batch(setup, capsys):
    team, saves = setup
    folder, rec = cl.land_batch(team, ["D", "C", "A"], Path("/cfg"))
    assert rec["change_id"] == "A" and "batch" not in rec
    assert saves == [(team.dir / cl.LANDING_FILE, {
        "change_id": "A", "commit": "CA", "zone": "app", "position": "P1", "base": "BASE",
        "changed": ["a.py", "shared.py"], "time": "TIME"})]
    assert "skipped D: it waits for the next batch" in capsys.readouterr().out
    assert cl.refuse_conflicted_landing.call_args.kwargs["go_on"] is True


def test_nothing_landed_writes_no_record(setup):
    team, saves = setup
    assert cl.land_batch(team, ["D", "C"], Path("/cfg")) == (None, None)
    assert saves == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
