"""Team.save_state, bound in the class body in team/team.py."""
from .keep_disk_writes import keep_disk_writes
from .merge_starts import merge_starts
from .merge_stops import merge_stops


def save_state(self, st: dict, base: dict | None = None) -> None:
    with self.state_lock():
        disk = self._read_state()
        # Untouched fields first, then the timestamp rules: merge_starts last restores a later wake the caller cleared.
        if base is not None:
            keep_disk_writes(st, base, disk)
            merge_stops(st, base, disk)
        merge_starts(st, disk)
        self._write_state(st)
