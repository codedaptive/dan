"""A seat's append-only launch history, `<seat home>/.recovery-launches.jsonl`.

An unreadable or malformed history raises; nothing is skipped or rewritten."""
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from dan.ports.files import Files
from dan.team.team_recovery_records import check_record, is_text, row_identity, seat_launches, start_bindings
from dan.team.team_recovery_session import recovery_session


class LaunchHistory:
    def __init__(self, files: Files, seat_home: Path):
        self.files = files
        self.seat_home = seat_home
        self.path = seat_home / ".recovery-launches.jsonl"

    def append(self, record: dict) -> bool:
        """A launch is recorded once per team, seat and start id, a compaction or a delivery once per those and its
        delivery_id (a compaction's delivered_at for a row without one), a clear once per conversation the current
        start has not bound: any other record changes nothing. True when the row was written."""
        check_record(record)
        rows = self._rows()
        if record["kind"] == "clear":
            bound = start_bindings(rows, record["team"], record["seat"], record["start_id"])
            new = bool(bound) and all(row["conversation_id"] != record["conversation_id"] for row in bound)
        else:
            new = all(row_identity(row) != row_identity(record) for row in rows)
        if new:
            self.files.ensure_folder(self.seat_home)
            self.files.append(self.path, json.dumps(record) + "\n", mode=0o600)
        return new

    def current(self, team: str, seat: str, start_id: str) -> dict | None:
        """The seat's newest launch, only when it is this start."""
        rows = start_bindings(self._rows(), team, seat, start_id)
        return rows[0] if rows else None

    def latest_binding(self, team: str, seat: str, start_id: str) -> dict | None:
        """The current start's newest clear row, else its launch; None when `start_id` is not current."""
        rows = start_bindings(self._rows(), team, seat, start_id)
        return rows[-1] if rows else None

    def binding(self, team: str, seat: str, start_id: str, conversation_id: str) -> dict | None:
        """The current start's launch or clear row that bound this conversation."""
        rows = start_bindings(self._rows(), team, seat, start_id)
        return next((row for row in rows if row["conversation_id"] == conversation_id), None)

    def prior(self, team: str, seat: str, start_id: str) -> list[dict]:
        """The bound launches before the current start `start_id`, newest first."""
        rows = seat_launches(self._rows(), team, seat)
        if not rows or rows[-1]["start_id"] != start_id:
            return []
        return [row for row in reversed(rows[:-1]) if row["conversation_id"] is not None]

    def compaction(self, team: str, seat: str, start_id: str, delivery_id: str | None) -> dict | None:
        """The compaction row of exactly this delivery; None without a delivery_id."""
        if not is_text(delivery_id):
            return None
        wanted = (team, seat, start_id, delivery_id, None)
        return next((row for row in self._rows() if row["kind"] == "compact" and row_identity(row) == wanted), None)

    def delivery(self, team: str, seat: str, start_id: str, delivery_id: str) -> dict | None:
        """The delivery row of exactly this delivery."""
        wanted = (team, seat, start_id, "delivery", delivery_id)
        return next((row for row in self._rows() if row_identity(row) == wanted), None)

    @staticmethod
    def draft(seat_home: str, team: str, seat: str, start_id: str | None, starting_at: float,
              binding: dict) -> dict | None:
        """The launch a state record holds until `settle` writes it; `binding` is write_launch_script's. None for
        a start without a start id."""
        if not (start_id and binding):
            return None
        record = {"team": team, "seat": seat, "start_id": start_id, **binding,
                  "started_at": datetime.fromtimestamp(starting_at, timezone.utc).isoformat()}
        return {"seat_home": seat_home, "record": record}

    @classmethod
    def settle(cls, files: Files, log: Callable[[str], None], key: str, rec: dict, *,
               superseded: bool = False) -> bool:
        """Write `rec`'s queued rows oldest first, then its pending launch when due, then the compaction rows that
        waited for that launch. `rec` keeps each until it is appended; False says it still holds one. A storage
        fault is noted on the row, so persist `rec`."""
        try:
            for draft in rec.get("launch_backlog", ()):
                if not _waits(draft, rec.get("launch_draft")):
                    cls(files, Path(draft["seat_home"])).append(draft["record"])
                    rec["launch_backlog"] = [other for other in rec["launch_backlog"] if other is not draft]
            draft = rec.get("launch_draft")
            if not draft:
                return True
            row = _due_row(files, rec, draft, superseded)
            if row is None:
                return False
            draft["record"] = row
            cls(files, Path(draft["seat_home"])).append(row)
        except (OSError, ValueError) as error:
            _note_fault(log, key, draft, error)
            return False
        rec["launch_draft"] = None
        return cls.settle(files, log, key, rec)

    @classmethod
    def supersede(cls, files: Files, log: Callable[[str], None], key: str, rec: dict) -> None:
        """Before another start replaces `rec`'s pending launch, fix the row it will be while its session record is
        still its own, queue it behind the earlier unwritten ones, ahead of its own compaction rows, and write what
        can be written."""
        draft = rec.get("launch_draft")
        if draft:
            row = _due_row(files, rec, draft, True)
            queued = [*rec.get("launch_backlog", ()), draft | {"record": row}]
            rec["launch_backlog"] = sorted(queued, key=lambda other: _waits(other, draft))
            rec["launch_draft"] = None
        cls.settle(files, log, key, rec)

    def _rows(self) -> list[dict]:
        if not self.files.exists(self.path):
            return []
        *lines, partial = self.files.read_text(self.path).split("\n")
        if partial:
            raise ValueError(f"malformed launch history, unfinished last line: {self.path}")
        rows = [json.loads(line) for line in lines]
        for row in rows:
            check_record(row)
        if len({row_identity(row) for row in rows}) != len(rows):
            raise ValueError(f"malformed launch history, a row is recorded twice: {self.path}")
        return rows


def _due_row(files: Files, rec: dict, draft: dict, superseded: bool) -> dict | None:
    """The row to write now, or None while the launch stays pending. A conversation id is kept only for a start
    whose spawn `rec` records; a start replaced without one is written with no id."""
    record = draft["record"]
    current = rec.get("start_id") == record["start_id"]
    replaced = superseded or not current
    spawned = (current and bool(rec.get("address")) and rec.get("started_at") is not None
               and rec["started_at"] == rec.get("starting_at"))
    if not spawned:
        return record | {"conversation_id": None} if replaced else None
    if record["conversation_id"] is None:
        session = recovery_session(files, Path(draft["seat_home"]), harness=rec.get("harness"), team=record["team"],
                                   seat=record["seat"], start_id=record["start_id"], source="startup")
        record = record | {"conversation_id": session and session[0]}
    if record["conversation_id"] is None and not replaced and rec.get("ended_at") is None:
        return None
    return record


def _waits(queued: dict, launch: dict | None) -> bool:
    """A compaction row of the still unwritten `launch` is written after it."""
    record = queued["record"]
    return bool(launch) and record["kind"] == "compact" and row_identity(record)[:3] == row_identity(launch["record"])[:3]


def _note_fault(log: Callable[[str], None], key: str, draft: dict, error: Exception) -> None:
    if not draft.get("write_fault_noted"):
        draft["write_fault_noted"] = True
        log(f"fault: {key}: launch history not written: {error}")
