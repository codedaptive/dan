# codechi:test zit
from copy import deepcopy

import pytest

from dan.model.mail import FLAG_NO_WAKE
from dan.model.scheduler import START_GRACE_S
from dan.scheduler.constants import PROBE_S
from dan.scheduler.unstaffed_lanes import _probe_due
from dan.testing import scheduler as loop
from loop_support import UnstaffedSetup


class TestUnstaffedProbe(UnstaffedSetup):
    @pytest.fixture(autouse=True)
    def setup_case(self):
        self.setUp()

    @pytest.mark.parametrize("case", ["broadcast", "team_held", "refresh"])
    def test_probe_goes_to_a_seat_plan_would_start(self, case):
        self.team.session("b").kind = "lane"
        self.rt.tick()
        for index in range(3):
            for key in ("a", "b"):
                assert self.rt.start(self.team.session(key), self.team.load_state())
            self._advance()
            if index == 2:
                if case == "broadcast":
                    self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "broadcast", flags=FLAG_NO_WAKE)
                elif case == "team_held":
                    self._mail()
                    self.team.held = lambda k: k == "a"
                elif case == "refresh":
                    self._mail()
                    mid = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "broadcast", flags=FLAG_NO_WAKE)
                    state = self.team.load_state()
                    state["a"]["refresh_mids"] = [mid]
                    self.team.save_state(state)
                self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "do the work")
            self.rt.tick()
        assert len(self.herdr.runs) == 6
        loop.clock.wall_ns += 3600 * 1_000_000_000
        self.rt.tick()
        assert len(self.herdr.runs) == 7
        assert self.herdr.runs[-1][0] == "p-b"

    def test_seen_up_start_is_not_a_failed_start(self):
        session = self.team.session("a")
        self.rt.tick()
        for _ in range(3):
            assert self.rt.start(session, self.team.load_state())
            self.herdr.status["a"] = "idle"
            self.rt.tick()
            self.herdr.status["a"] = "absent"
            self._advance()
            self.rt.tick()
        mid = self._mail()
        self.rt.tick()
        assert len(self.herdr.runs) == 4
        assert self.store.get(mid)["state"] == "delivered"
        assert self._faults() == []

    def test_entry_change_resets_failures_before_hold(self):
        mid = self._mail()
        for _ in range(2):
            self.rt.tick()
            self._advance()
        session = self.team.session("a")
        session.cwd = loop.root / "new-cwd"
        loop.files.ensure_folder(session.cwd)
        for _ in range(2):
            self.rt.tick()
            self._advance()
        self.rt.tick()
        assert len(self.herdr.runs) == 5
        assert self.store.get(mid)["state"] == "delivered"
        assert self._faults() == []

    def test_failed_start_hold_ends_when_folder_reappears(self):
        session = self.team.session("a")
        session.cwd = loop.root / "launch-cwd"
        loop.files.ensure_folder(session.cwd)
        mid = self._mail()
        for _ in range(3):
            self.rt.tick()
            self._advance()
        self.rt.tick()
        loop.files.remove_tree(session.cwd)
        self.rt.tick()
        loop.files.ensure_folder(session.cwd)
        self.rt.tick()
        assert len(self.herdr.runs) == 4
        assert self.store.get(mid)["state"] == "delivered"

    def test_probe_due_does_not_change_inputs(self):
        episode = {"cwd_missing": False, "probe_at": 100}
        rec = {"starting_at": 100, "unstaffed": episode}
        original_episode, original_rec = deepcopy(episode), deepcopy(rec)
        _probe_due(self.rt, "a", rec, episode, 100)
        assert episode == original_episode
        assert rec == original_rec

    @pytest.mark.parametrize("outcome", ["timing", "up", "failed"])
    def test_failed_start_hold_hourly_probe(self, outcome):
        loop.clock.wall_ns = 1_800_000_000 * 1_000_000_000
        mid = self._mail()
        for _ in range(3):
            self.rt.tick()
            self._advance()
        self.rt.tick()
        lines = self._faults()
        loop.clock.wall_ns += (PROBE_S - 1) * 1_000_000_000
        self.rt.tick()
        assert len(self.herdr.runs) == 3
        loop.clock.wall_ns += 1_000_000_000
        self.rt.tick()
        assert len(self.herdr.runs) == 4
        if outcome == "up":
            self.herdr.status["a"] = "idle"
            self.rt.tick()
            assert self.store.get(mid)["state"] == "delivered"
            assert "unstaffed" not in self.team.load_state()["a"]
        elif outcome == "failed":
            assert self.team.load_state()["a"]["starting_at"] == 1_800_003_963
            self._advance()
            self.rt.tick()
            assert self.team.load_state()["a"]["unstaffed"]["probe_at"] == 1_800_007_563
            self.rt.tick()
            assert len(self.herdr.runs) == 4
            assert self.team.load_state()["a"]["unstaffed"]["probe_at"] == 1_800_007_563
            assert len(self._faults()) == 1
            assert self._faults() == lines
            loop.clock.wall_ns += (PROBE_S - START_GRACE_S - 1) * 1_000_000_000
            self.rt.tick()
            assert len(self.herdr.runs) == 5
            assert self._faults() == lines

    def test_simultaneous_holds_probe_on_different_ticks(self):
        self.team.session("b").kind = "lane"
        self.rt.tick()
        for index in range(3):
            for key in ("a", "b"):
                assert self.rt.start(self.team.session(key), self.team.load_state())
            self._advance()
            if index == 2:
                self._mail()
                self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "do the work")
            self.rt.tick()
        assert len(self.herdr.runs) == 6
        loop.clock.wall_ns += 3600 * 1_000_000_000
        self.rt.tick()
        assert len(self.herdr.runs) == 7
        self._advance()
        self.rt.tick()
        assert len(self.herdr.runs) == 8
        assert {self.herdr.runs[-2][0], self.herdr.runs[-1][0]} == {"p-a", "p-b"}
