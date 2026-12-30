"""Team.save_state, bound in the class body in team/team.py."""
from .merge_state import keep_disk_writes, merge_starts, merge_stops
from .team_launch_history import LaunchHistory


def save_state(self, st: dict, base: dict | None = None) -> None:
    with self.state_lock():
        disk = self._read_state()
        if base is not None:
            keep_disk_writes(st, base, disk)
            merge_stops(st, base, disk)
        merge_starts(st, disk)
        for key, rec in st.items():
            if isinstance(rec, dict) and (rec.get("launch_draft") or rec.get("launch_backlog")):
                LaunchHistory.settle(self.ports.files, self.ports.log, key, rec)
        self._write_state(st)
