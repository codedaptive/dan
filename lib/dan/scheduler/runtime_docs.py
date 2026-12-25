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


def _waiting(meta: dict, s, status: dict, st: dict, now: float) -> str | None:
    n = meta["job"]["id"]
    if status.get(s.key, "absent") == "absent":
        return f"docs: {s.display} is away; job {n} waits"
    if meta.get("seen") and ready(status, st, s.key, now):
        return f"docs: job {n} waits for {s.display}'s docs-done"
    return None


def _pass(self, status: dict, st: dict, now: float, meta: dict) -> str | None:
    queue = self.ports.docs_queue()
    root = self.team.data.root
    name = seat_name(self.team.data.manifest or {}, "docs")
    s = self.team.session(name)
    job = meta.get("job")
    if job:
        if s is None:
            return f"docs: no session for the docs seat {name}; job {job['id']} waits"

        def closed(root, job_id: int) -> bool:
            nonlocal job
            job = queue.docs_next(root)
            return job is None or job["jobs"][0]["id"] > job_id

        go_on, text = in_flight(self, status, st, now, meta, s, closed, root)
        if not go_on:
            return text if text is not None else _waiting(meta, s, status, st, now)
    else:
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
    """Start the docs seat when the queue has work and hand it one job at a time when ready.
    Wait for the seat to close its job before handing it another. Nothing while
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
