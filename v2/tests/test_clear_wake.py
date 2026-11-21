"""clear_wake (work order staff-agent-resume): a cancelled resume's wake is cleared in the state file, a later wake
is kept. Unit tests: a fake team whose state is a dict and whose lock records that it was held."""
import sys
import pytest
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


@pytest.mark.parametrize("disk, upto, want, write_count, expected_disk, empty_writes", [
    pytest.param({"a": {"wake_requested": 1030.0, "sid": "s"}}, 1030.0, None, 1, None, False, id="cancelled"),
    pytest.param({"a": {"wake_requested": 1000.0}}, 1030.0, None, 1, None, False, id="earlier"),
    pytest.param({"a": {"wake_requested": 1500.0}}, 1030.0, 1500.0, 0, None, False, id="later"),
    pytest.param({"a": {"wake_requested": None}}, 1030.0, None, 0, None, False, id="no-wake"),
    pytest.param({"a": {}}, 1030.0, None, 0, None, False, id="no-field"),
    pytest.param({"a": {"wake_requested": 1030.0, "sid": "s"}, "b": {"wake_requested": 1010.0}},
                 1030.0, None, None, {"a": {"wake_requested": None, "sid": "s"},
                                      "b": {"wake_requested": 1010.0}}, False, id="other-fields"),
    pytest.param({"b": {"wake_requested": 1010.0}}, 1030.0, None, None,
                 {"b": {"wake_requested": 1010.0}}, True, id="no-record"),
])
def test_clear_wake(disk, upto, want, write_count, expected_disk, empty_writes):
    team = FakeTeam(disk)
    clear_wake(team, "a", upto)
    if write_count is not None:
        assert team.disk["a"].get("wake_requested") == want
        assert len(team.writes) == write_count
    if expected_disk is not None:
        assert team.disk == expected_disk
    if empty_writes:
        assert team.writes == []
