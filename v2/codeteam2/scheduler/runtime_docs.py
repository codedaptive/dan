"""Runtime.docs: the docs seat started and handed the team's docs queue, one job at a time."""
from ..team.docs_seat_name import docs_seat_name
from ..start_or_hold import start_or_hold
from .constants import READY, READY_STABLE_S, START_GRACE_S
from .load_docs_queue import load_docs_queue

_IN_FLIGHT = ("job", "mid", "key", "seen", "stale", "away")


def _check_seen(self, meta: dict, st: dict) -> None:
    mid = meta["mid"]
    row = self.store.get(mid)
    rec = st.get(meta["key"], {})
    if not meta["seen"] and row and row["state"] == "delivered" and (
            meta.get("stale") is None or row["attempts"] != meta["stale"]) and (
            mid in (rec.get("last_mids") or []) or mid in (rec.get("startup_mids") or [])):
        meta["seen"] = True


def _ready(status: dict, st: dict, key: str, now: float) -> bool:
    rec = st.get(key, {})
    if status.get(key) not in READY or rec.get("awaiting_turn"):
        return False
    start = rec.get("starting_at")
    return bool(rec.get("first_turn_seen") or not start or now - start >= START_GRACE_S or (
        now - rec.get("state_since", now) >= READY_STABLE_S and now - start >= 2 * READY_STABLE_S))


def _hand(self, meta: dict, s, job: dict, st: dict) -> None:
    body = (f"docs fix job {job['id']}: commit {job['commit']}; report {job['report']}" if job.get("kind") == "fix"
            else f"docs job {job['id']}: squash {', '.join(job['squash'])}; requests {', '.join(job['requests'])}; "
            f"files {', '.join(job['files'])}")
    mid = self.store.add("general", "codeteam", "REQUEST", s.display, s.key, body)
    meta.update(job=job, mid=mid, key=s.key, seen=False, stale=None, away=False)
    self.deliver(s, mid, st)
    _check_seen(self, meta, st)


def _start(self, s, st: dict, now: float, what: str) -> str | None:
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
        _check_seen(self, meta, st)


def _in_flight(self, status: dict, st: dict, now: float, meta: dict, s, queue, root) -> tuple[bool, str | None]:
    key = meta["key"]
    absent = status.get(key, "absent") == "absent"
    if absent and not meta.get("away"):
        _left(self, meta)
    _check_seen(self, meta, st)
    if absent:
        text = _start(self, s, st, now, meta["job"]["id"])
        _check_seen(self, meta, st)
        return False, text
    meta["away"] = False
    if not meta["seen"] and meta.get("stale") is not None and _ready(status, st, key, now):
        _redeliver(self, meta, s, st)
        return False, None
    row = self.store.get(meta["mid"])
    if meta["seen"] and not (row and row["state"] == "delivered"):
        meta["seen"] = False
        meta["stale"] = None
        return False, None
    if not (meta["seen"] and _ready(status, st, key, now)):
        return False, None
    queue.docs_done(root, meta["job"]["id"])
    for field in _IN_FLIGHT:
        meta.pop(field, None)
    return True, None


def _pass(self, status: dict, st: dict, now: float, meta: dict) -> str | None:
    queue = load_docs_queue()
    root = self.team.t.root
    name = docs_seat_name(getattr(self.team.t, "m", None))
    s = self.team.session(name)
    if meta.get("job"):
        if s is None:
            return f"docs: no session for the docs seat {name}; job {meta['job']['id']} waits"
        go_on, text = _in_flight(self, status, st, now, meta, s, queue, root)
        if not go_on:
            return text
    job = queue.docs_next(root)
    if job is None:
        return None
    if s is None:
        return f"docs: no session for the docs seat {name}; job {job['id']} waits"
    if status.get(s.key, "absent") == "absent":
        return _start(self, s, st, now, job["id"])
    if _ready(status, st, s.key, now):
        _hand(self, meta, s, job, st)
    return None


def docs(self, status: dict, st: dict, now: float) -> None:
    """Start the docs seat when the docs queue has a job, hand it the next job once it is ready, and mark a job
    done through land's reader when the seat's turn on it has ended; one job in flight at a time. Nothing while
    the team is down or halted. A failure is logged once and retried next tick; it never stops the loop."""
    if (self.team.dir / "down").exists() or getattr(self.team, "halted", lambda: False)():
        return
    meta = st.setdefault("_docs", {})
    try:
        text = _pass(self, status, st, now, meta)
    except Exception as e:
        text = f"docs: {type(e).__name__}: {e}"
    if text is None:
        meta.pop("logged", None)
    elif meta.get("logged") != text:
        meta["logged"] = text
        self.log(text)
