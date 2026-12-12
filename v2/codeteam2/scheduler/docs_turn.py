from ..start_or_hold import start_or_hold
from .constants import READY, READY_STABLE_S, START_GRACE_S

_IN_FLIGHT = ("job", "mid", "key", "seen", "stale", "away")


def check_seen(self, meta: dict, st: dict) -> None:
    mid = meta["mid"]
    row = self.store.get(mid)
    rec = st.get(meta["key"], {})
    if not meta["seen"] and row and row["state"] == "delivered" and (
            meta.get("stale") is None or row["attempts"] != meta["stale"]) and (
            mid in (rec.get("last_mids") or []) or mid in (rec.get("startup_mids") or [])):
        meta["seen"] = True


def ready(status: dict, st: dict, key: str, now: float) -> bool:
    rec = st.get(key, {})
    if status.get(key) not in READY or rec.get("awaiting_turn"):
        return False
    start = rec.get("starting_at")
    return bool(rec.get("first_turn_seen") or not start or now - start >= START_GRACE_S or (
        now - rec.get("state_since", now) >= READY_STABLE_S and now - start >= 2 * READY_STABLE_S))


def start(self, s, st: dict, now: float, what: str) -> str | None:
    if self.team.held(s.key):
        return f"docs: {s.display} is held; job {what} waits"
    if now - (st.get(s.key, {}).get("starting_at") or 0) >= START_GRACE_S:
        start_or_hold(self, s, st, now)
    return None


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


def in_flight(self, status: dict, st: dict, now: float, meta: dict, s, queue, root) -> tuple[bool, str | None]:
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
    row = self.store.get(meta["mid"])
    if meta["seen"] and not (row and row["state"] == "delivered"):
        meta["seen"] = False
        meta["stale"] = None
        return False, None
    if not (meta["seen"] and ready(status, st, key, now)):
        return False, None
    queue.docs_done(root, meta["job"]["id"])
    for field in _IN_FLIGHT:
        meta.pop(field, None)
    return True, None
