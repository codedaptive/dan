from collections.abc import Callable
from pathlib import Path

from .check_seen import check_seen
from .ready import ready
from .start import start

_IN_FLIGHT = ("job", "mid", "key", "seen", "stale", "away")


def _left(self, meta: dict) -> None:
    meta["away"] = True
    if meta["seen"]:
        meta["seen"] = False
        meta["stale"] = self.store.get(meta["mid"])["attempts"]


def _redeliver(self, meta: dict, s, st: dict) -> None:
    row = self.store.get(meta["mid"])
    if row and row["state"] == "delivered" and row["attempts"] == meta["stale"]:
        self.deliver(s, meta["mid"], st)
        check_seen(self, meta, st)


def in_flight(self, status: dict, st: dict, now: float, meta: dict, s,
              closed: Callable[[Path, int], bool], root: Path) -> tuple[bool, str | None]:
    key = meta["key"]
    absent = status.get(key, "absent") == "absent"
    if absent and not meta.get("away"):
        _left(self, meta)
    check_seen(self, meta, st)
    if absent:
        text = start(self, s, st, now, meta["job"]["id"])
        check_seen(self, meta, st)
        return False, text
    meta["away"] = False
    if not meta["seen"] and meta.get("stale") is not None and ready(status, st, key, now):
        _redeliver(self, meta, s, st)
        return False, None
    return _finish(self, status, st, now, meta, closed, root), None


def _finish(self, status, st, now, meta, closed, root) -> bool:
    row = self.store.get(meta["mid"])
    if meta["seen"] and not (row and row["state"] == "delivered"):
        meta["seen"] = False
        meta["stale"] = None
        return False
    if not (meta["seen"] and ready(status, st, meta["key"], now)):
        return False
    if not closed(root, meta["job"]["id"]):
        return False
    for field in _IN_FLIGHT:
        meta.pop(field, None)
    return True
