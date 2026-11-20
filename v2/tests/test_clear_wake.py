"""clear_wake (work order staff-agent-resume): a cancelled resume's wake is cleared in the state file, a later wake
is kept. Unit tests: a fake team whose state is a dict and whose lock records that it was held."""
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.clear_wake import clear_wake  # noqa: E402


class FakeTeam:
    def __init__(self, disk):
        self.disk = disk
        self.locked = False
        self.writes = []

    @contextmanager
    def state_lock(self):
        self.locked = True
        try:
            yield
        finally:
            self.locked = False

    def _read_state(self):
        assert self.locked, "read outside the state lock"
        return {k: dict(v) for k, v in self.disk.items()}

    def _write_state(self, st):
        assert self.locked, "write outside the state lock"
        self.writes.append(st)
        self.disk = st


class ClearWakeTests(unittest.TestCase):
    def test_every_case(self):
        cases = [
            ("the cancelled wake", {"a": {"wake_requested": 1030.0, "sid": "s"}}, 1030.0, None, 1),
            ("an earlier wake", {"a": {"wake_requested": 1000.0}}, 1030.0, None, 1),
            ("a later wake (launch since the load)", {"a": {"wake_requested": 1500.0}}, 1030.0, 1500.0, 0),
            ("no wake", {"a": {"wake_requested": None}}, 1030.0, None, 0),
            ("no wake field", {"a": {}}, 1030.0, None, 0),
        ]
        for why, disk, upto, want, writes in cases:
            with self.subTest(why):
                team = FakeTeam(disk)
                clear_wake(team, "a", upto)
                self.assertEqual(team.disk["a"].get("wake_requested"), want)
                self.assertEqual(len(team.writes), writes)

    def test_other_sessions_and_fields_are_kept(self):
        team = FakeTeam({"a": {"wake_requested": 1030.0, "sid": "s"}, "b": {"wake_requested": 1010.0}})
        clear_wake(team, "a", 1030.0)
        self.assertEqual(team.disk, {"a": {"wake_requested": None, "sid": "s"}, "b": {"wake_requested": 1010.0}})

    def test_no_record_for_the_session(self):
        team = FakeTeam({"b": {"wake_requested": 1010.0}})
        clear_wake(team, "a", 1030.0)
        self.assertEqual(team.disk, {"b": {"wake_requested": 1010.0}})
        self.assertEqual(team.writes, [])


if __name__ == "__main__":
    unittest.main()
