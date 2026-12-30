"""A seat's append-only launch history, `<seat home>/.recovery-launches.jsonl`.

An unreadable or malformed history raises; nothing is skipped or rewritten."""
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from dan.ports.files import Files
from dan.team.team_recovery_records import check_record, is_text
from dan.team.team_recovery_session import recovery_session


class LaunchHistory:
    def __init__(self, files: Files, seat_home: Path):
        self.files = files
        self.seat_home = seat_home
        self.path = seat_home / ".recovery-launches.jsonl"

    def append(self, record: dict) -> None:
        """A launch is recorded once per team, seat and start id, a compaction once per those and its delivery_id
        (its delivered_at for a row without one): a later record for it, equal or not, changes nothing."""
        check_record(record)
        if all(_identity(row) != _identity(record) for row in self._rows()):
            self.files.ensure_folder(self.seat_home)
            self.files.append(self.path, json.dumps(record) + "\n", mode=0o600)

    def current(self, team: str, seat: str, start_id: str) -> dict | None:
        """The seat's newest launch, only when it is this start."""
        rows = self._launches(team, seat)
        return rows[-1] if rows and rows[-1]["start_id"] == start_id else None

    def prior(self, team: str, seat: str, start_id: str) -> list[dict]:
        """The bound launches before the current start `start_id`, newest first."""
        rows = self._launches(team, seat)
        if not rows or rows[-1]["start_id"] != start_id:
            return []
        return [row for row in reversed(rows[:-1]) if row["conversation_id"] is not None]

    def compaction(self, team: str, seat: str, start_id: str, delivery_id: str | None) -> dict | None:
        """The compaction row of exactly this delivery; None without a delivery_id."""
        if not is_text(delivery_id):
            return None
        wanted = (team, seat, start_id, delivery_id, None)
        return next((row for row in self._rows() if row["kind"] == "compact" and _identity(row) == wanted), None)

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

    def _launches(self, team: str, seat: str) -> list[dict]:
        return [row for row in self._rows()
                if row["kind"] != "compact" and (row["team"], row["seat"]) == (team, seat)]

    def _rows(self) -> list[dict]:
        if not self.files.exists(self.path):
            return []
        *lines, partial = self.files.read_text(self.path).split("\n")
        if partial:
            raise ValueError(f"malformed launch history, unfinished last line: {self.path}")
        rows = [json.loads(line) for line in lines]
        for row in rows:
            check_record(row)
        if len({_identity(row) for row in rows}) != len(rows):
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
    return bool(launch) and record["kind"] == "compact" and _identity(record)[:3] == _identity(launch["record"])[:3]


def _note_fault(log: Callable[[str], None], key: str, draft: dict, error: Exception) -> None:
    if not draft.get("write_fault_noted"):
        draft["write_fault_noted"] = True
        log(f"fault: {key}: launch history not written: {error}")


def _identity(record: dict) -> tuple[str, str, str, str | None, str | None]:
    token = record.get("delivery_id") if record["kind"] == "compact" else None
    return record["team"], record["seat"], record["start_id"], token, None if token else record.get("delivered_at")
