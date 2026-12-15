"""HostReservation: a time-capped hold on a validation host, which Stage 6 honours by starting no new run there.

D510 (Orc-Aimodel #4461, 2026-11-15): aimodel's timed runs on alphaLLM (S-208) start only when no land-check runs
there and are rerun when moot's Stage 6 adds a row during them, and moot's Stage 6 adds one about every 7 minutes,
so a long timed run rarely finishes clean. The timed-run step takes a reservation for its run; while it holds, a
team whose Stage 6 host is that host starts no new validation there (a run already going finishes), so only its
promotion waits. A reservation ends when it is released or when its time runs out, whichever comes first, and never
lasts longer than MAX_MINUTES, so a step that dies before it releases holds nothing for long.
One file per host, `<run>/host-reservations/<host>.json`: {"host", "by", "reason", "since", "until"} (epoch seconds).
"""
import json
import re
from pathlib import Path

from dan.timefmt.display import clock_text

MAX_MINUTES = 90          # S-129's timed run takes about 20 minutes; this bounds how long a promotion can wait
HOST_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class HostReservation:
    """Reservations under `run_dir` (codeteam's run/ folder, shared by every team on this machine)."""

    def __init__(self, run_dir: Path, *, ports):
        self.ports = ports
        self.folder = Path(run_dir) / "host-reservations"

    def _path(self, host: str) -> Path:
        if not HOST_NAME.fullmatch(host or ""):
            raise ValueError(f"not a host name: {host!r}")
        return self.folder / f"{host}.json"

    def held(self, host: str, now: float) -> dict | None:
        """The live reservation of `host`, or None. An unreadable file holds nothing: it must not stop Stage 6."""
        try:
            row = json.loads(self.ports.files.read_text(self._path(host)))
            return row if float(row["until"]) > now else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def take(self, host: str, minutes: float, by: str, reason: str, now: float) -> dict:
        """Reserve `host` for `minutes` from `now`. Taking it again by the same holder replaces the old end time.
        Raises ValueError for a time outside 0 < minutes <= MAX_MINUTES or a host another holder has reserved."""
        if not 0 < minutes <= MAX_MINUTES:
            raise ValueError(f"a reservation lasts more than 0 and at most {MAX_MINUTES} minutes, not {minutes:g}")
        live = self.held(host, now)
        if live and live.get("by") != by:
            until = clock_text(self.ports.localtime(float(live["until"])))
            raise ValueError(f"{host} is reserved by {live.get('by')} until {until}: {live.get('reason')}")
        row = {"host": host, "by": by, "reason": reason, "since": now, "until": now + minutes * 60}
        path = self._path(host)
        self.ports.files.ensure_folder(path.parent)
        tmp = path.with_suffix(f".{self.ports.pid}.tmp")
        self.ports.files.write_text(tmp, json.dumps(row) + "\n")
        self.ports.files.move_atomic(tmp, path)
        return row

    def release(self, host: str, by: str, now: float) -> bool:
        """End `by`'s reservation of `host` (or an expired one). False when another holder's live one stands."""
        live = self.held(host, now)
        if live and live.get("by") != by:
            return False
        self.ports.files.remove(self._path(host), missing_ok=True)
        return True
