"""Runtime.docs: the docs seat started and handed the team's docs queue, one job at a time."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.paths.new_stored_names import NEW_STORED

from .check_seen import check_seen
from .in_flight import in_flight
from .ready import ready
from .start import start


def _hand(self, meta: dict, s, job: dict, st: dict) -> None:
    body = (f"docs fix job {job['id']}: commit {job['commit']}; report {job['report']}" if job.get("kind") == "fix"
            else f"docs job {job['id']}: squash {', '.join(job['squash'])}; requests {', '.join(job['requests'])}; "
            f"files {', '.join(job['files'])}")
    mid = self.store.add("general", NEW_STORED.sender, "REQUEST", s.display, s.key, body)
    meta.update(job=job, mid=mid, key=s.key, seen=False, stale=None, away=False)
    self.deliver(s, mid, st)
    check_seen(self, meta, st)


def _pass(self, status: dict, st: dict, now: float, meta: dict) -> str | None:
    queue = self.ports.docs_queue()
    root = self.team.data.root
    name = seat_name(self.team.data.manifest or {}, "docs")
    s = self.team.session(name)
    if meta.get("job"):
        if s is None:
            return f"docs: no session for the docs seat {name}; job {meta['job']['id']} waits"
        go_on, text = in_flight(self, status, st, now, meta, s, queue, root)
        if not go_on:
            return text
    job = queue.docs_next(root)
    if job is None:
        return None
    if s is None:
        return f"docs: no session for the docs seat {name}; job {job['id']} waits"
    if status.get(s.key, "absent") == "absent":
        return start(self, s, st, now, job["id"])
    if ready(status, st, s.key, now):
        _hand(self, meta, s, job, st)
    return None


def docs(self, status: dict, st: dict, now: float) -> None:
    """Start the docs seat when the docs queue has a job, hand it the next job once it is ready, and mark a job
    done through land's reader when the seat's turn on it has ended; one job in flight at a time. Nothing while
    the team is down or halted. A failure is logged once and retried next tick; it never stops the loop."""
    if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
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
