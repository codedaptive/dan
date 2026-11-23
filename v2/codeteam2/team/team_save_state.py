"""Team.save_state, bound in the class body in team/team.py."""
from .keep_disk_writes import keep_disk_writes
from .merge_starts import merge_starts


def save_state(self, st: dict, base: dict | None = None) -> None:
    with self.state_lock():
        disk = self._read_state()
        # Disk writes first, so merge_starts still restores a later disk wake the caller cleared.
        if base is not None:
            keep_disk_writes(st, base, disk)
        merge_starts(st, disk)
        self._write_state(st)
