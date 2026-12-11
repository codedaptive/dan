"""A seat's session history survives starts on disk and in the tick state."""
import copy

from codeteam2 import scheduler
from codeteam2.scheduler import Runtime
from conftest import DiskTeam, FakeHerdr, integration_module, real_store

pytestmark = integration_module


def test_start_keeps_earlier_sids_on_disk_and_in_tick(tmp_path, monkeypatch):
    team = DiskTeam(tmp_path, ["a"])
    team.session("a").kind = "staff"
    herdr = FakeHerdr({"a": "absent"})
    clock = [1000.0]
    monkeypatch.setattr(scheduler, "ts", lambda: clock[0])
    sids = iter(["sid-first", "sid-second"])
    monkeypatch.setattr(team, "write_launch_script", lambda s, resume_sid=None, mail=None:
                        (tmp_path / "launch.sh", resume_sid or next(sids)))
    with real_store() as store:
        rt = Runtime(team, log=lambda _: None, herdr=herdr, store=store)
        rt.workspace = lambda create=True: "w1"
        st = {}
        assert rt.start(team.session("a"), st)
        clock[0] = 2000.0
        assert rt.start(team.session("a"), st)
        second = (copy.deepcopy(team.load_state()["a"]), copy.deepcopy(st["a"]))
        clock[0] = 3000.0
        assert rt.start(team.session("a"), st, resume=True)
        resumed = (team.load_state()["a"], st["a"])

    for disk, tick in (second, resumed):
        for record in (disk, tick):
            assert record["sid"] == "sid-second"
            assert record.get("earlier_sids") == [{"sid": "sid-first", "ended_at": 2000.0}]
    assert second[0]["starting_at"] == second[1]["starting_at"] == 2000.0
    assert resumed[0]["starting_at"] == resumed[1]["starting_at"] == 3000.0


def test_start_keeps_disk_and_unsaved_tick_sids(tmp_path, monkeypatch):
    team = DiskTeam(tmp_path, ["a"])
    team.session("a").kind = "staff"
    team.save_state({"a": {"sid": "A"}})
    st = {"a": {"sid": "B", "earlier_sids": [{"sid": "A", "ended_at": 1500.0}]}}
    monkeypatch.setattr(scheduler, "ts", lambda: 3000.0)
    monkeypatch.setattr(team, "write_launch_script", lambda s, resume_sid=None, mail=None:
                        (tmp_path / "launch.sh", "C"))
    with real_store() as store:
        rt = Runtime(team, log=lambda _: None, herdr=FakeHerdr({"a": "absent"}), store=store)
        rt.workspace = lambda create=True: "w1"
        assert rt.start(team.session("a"), st)

    disk, tick = team.load_state()["a"], st["a"]
    assert (disk["sid"], tick["sid"]) == ("C", "C")
    assert (disk["starting_at"], tick["starting_at"]) == (3000.0, 3000.0)
    expected = [{"sid": "A", "ended_at": 1500.0}, {"sid": "B", "ended_at": 3000.0}]
    assert (disk.get("earlier_sids"), tick.get("earlier_sids")) == (expected, expected)
