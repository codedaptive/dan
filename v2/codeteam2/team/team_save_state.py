"""Team.save_state, bound in the class body in team/team.py."""
from .merge_starts import merge_starts


def save_state(self, st: dict) -> None:
    with self.state_lock():
        merge_starts(st, self._read_state())
        self._write_state(st)
