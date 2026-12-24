"""Unstaffed targets stop retrying until their launch conditions change."""

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import HerdrError
from dan.model.mail import FLAG_NO_WAKE
from dan.testing import scheduler as loop
from loop_support import UnstaffedSetup


class TestUnstaffedTarget(UnstaffedSetup):
    @pytest.fixture(autouse=True)
    def setup_case(self):
        self.setUp()
    @pytest.mark.parametrize("failure", ["absent", "ensure_pane"])
    def test_failed_starts_give_up(self, failure):
        mid = self._mail()
        attempts = []
        if failure == "ensure_pane":
            panes = self.herdr.panes
            self.herdr.panes = lambda ws=None: [p for p in panes(ws) if p["label"] != "a"]

            def fail_create(*args):
                attempts.append(args)
                raise HerdrError("pane_failed")

            self.herdr.tab_create = fail_create
        for index in range(5):
            self.rt.tick()
            if index == 0 and failure == "ensure_pane":
                self.rt.tick()
                assert len(attempts) == 1
            self._advance()
        count = len(attempts) if failure == "ensure_pane" else len(self.herdr.runs)
        assert count == 3
        assert self.store.get(mid)["state"] == "queued"
        lines = self._faults()
        assert len(lines) == 1
        assert parse_fault_line(lines[0]).reason.startswith("a: mail stays queued; ")
        self.rt.tick()
        assert self._faults() == lines

    @pytest.mark.parametrize("kind, mail, action", [
        ("lane", True, "mail stays queued"),
        ("staff", False, "not started"),
    ])
    def test_missing_cwd_gives_up_immediately(self, kind, mail, action):
        self.team.session("a").kind = kind
        mid = self._mail() if mail else None
        self.team.session("a").cwd = loop.root / "missing"
        self.rt.tick()
        assert self.herdr.runs == []
        if mail:
            assert self.store.get(mid)["state"] == "queued"
        lines = self._faults()
        assert len(lines) == 1
        assert parse_fault_line(lines[0]).reason.startswith(f"a: {action}; ")
        self.rt.tick()
        assert self.herdr.runs == []
        assert self._faults() == lines
        loop.clock.wall_ns += 3601 * 1_000_000_000
        self.rt.tick()
        assert self.herdr.runs == []
        assert self._faults() == lines

    @pytest.mark.parametrize("failure", ["missing_cwd", "failed_starts"])
    def test_start_resumes_when_launch_conditions_change(self, failure):
        mid = self._mail()
        session = self.team.session("a")
        if failure == "missing_cwd":
            session.cwd = loop.root / "missing"
            self.rt.tick()
            assert self.herdr.runs == []
            loop.files.ensure_folder(session.cwd)
        else:
            for _ in range(4):
                self.rt.tick()
                self._advance()
            assert len(self.herdr.runs) == 3
            session.cwd = loop.root / "new-cwd"
            loop.files.ensure_folder(session.cwd)
        before = len(self.herdr.runs)
        self.rt.tick()
        assert len(self.herdr.runs) == before + 1
        assert mid in self.team.load_state()["a"]["startup_mids"]
        assert self.store.get(mid)["state"] == "delivered"
        assert "do the work" in self.team.launched[1]

    @pytest.mark.parametrize("stop", ["down", "halted"])
    def test_direct_start_respects_team_stop(self, stop):
        mid = self._mail()
        if stop == "down":
            loop.write(self.team.dir / "down", "down")
        else:
            self.team.halted = lambda: True
        assert self.rt.start(self.team.session("a"), self.team.load_state()) is False
        assert self.herdr.runs == []
        assert not self.team.load_state().get("a", {}).get("starting_at")
        assert self.store.get(mid)["state"] == "queued"

    def test_first_prompt_excludes_no_wake_mail(self):
        mid = self._mail()
        broadcast = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "broadcast", flags=FLAG_NO_WAKE)
        attempts = self.store.get(broadcast)["attempts"]
        assert self.rt.start(self.team.session("a"), self.team.load_state())
        startup = self.team.load_state()["a"]["startup_mids"]
        request_state = self.store.get(mid)["state"]
        initial = self.store.get(broadcast)
        self._advance()
        self.rt.tick()
        after = self.store.get(broadcast)
        assert mid in startup
        assert request_state == "delivered"
        assert broadcast not in startup
        assert initial["state"] == "queued"
        assert initial["attempts"] == attempts
        assert after["state"] == "queued"
        assert after["attempts"] == attempts
