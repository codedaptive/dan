from pathlib import Path
from types import SimpleNamespace

from ..team.docs_review_seat_name import docs_review_seat_name
from .load_docs_queue import load_docs_queue
from .runtime_docs import _check_seen, _in_flight, _ready, _start


def _next(queue, root, meta) -> dict | None:
    rows = queue.docs_landed(root)
    if "high_water" not in meta:
        meta["high_water"] = rows[-1]["id"] if rows else 0
        return None
    for row in rows:
        if row["id"] <= meta["high_water"]:
            continue
        if row.get("kind") != "fix":
            return row
        meta["high_water"] = row["id"]
    return None


def _dispatch(self, status, st, now, meta, queue, manifest) -> str | None:
    root = self.team.t.root
    name = docs_review_seat_name(manifest)
    s = self.team.session(name)
    job = meta.get("job") or _next(queue, root, meta)
    if job is None:
        return None
    if s is None:
        return f"docs review: no session for {name}; job {job['id']} waits"
    commit = job["commit"]
    report = Path(root) / "land" / "docs-review" / f"{commit}.md"
    if "job" in meta:
        def done(root, job_id):
            meta["high_water"] = job_id
            try:
                queue.record_docs_review(root, commit, report)
            except Exception as e:
                self.log(f"docs review {commit}: {type(e).__name__}: {e}")

        return _in_flight(self, status, st, now, meta, s, SimpleNamespace(docs_done=done), root)[1]
    if status.get(s.key, "absent") == "absent":
        return _start(self, s, st, now, job["id"])
    if _ready(status, st, s.key, now):
        body = (f"docs review {job['id']}: commit {commit}; squash {job['squash']}; "
                f"write your report to {report}; its last line is GOOD or FIX")
        mid = self.store.add("general", "codeteam", "REQUEST", s.display, s.key, body)
        meta.update(job=job, mid=mid, key=s.key, seen=False, stale=None, away=False)
        self.deliver(s, mid, st)
        _check_seen(self, meta, st)
    return None


def docs_review(self, status: dict, st: dict, now: float) -> None:
    """Dispatch one landed docs commit at a time without blocking the loop."""
    try:
        if (self.team.dir / "down").exists() or getattr(self.team, "halted", lambda: False)():
            return
        queue = load_docs_queue()
        for method in ("docs_review_on", "docs_landed", "record_docs_review"):
            if not hasattr(queue, method):
                raise AttributeError(f"docs queue lacks {method}")
        manifest = getattr(self.team.t, "m", None) or {}
        if not queue.docs_review_on(manifest):
            return
        meta = st.setdefault("_docs_review", {})
        text = _dispatch(self, status, st, now, meta, queue, manifest)
    except Exception as e:
        meta = st.setdefault("_docs_review", {})
        text = f"docs review: {type(e).__name__}: {e}"
    if text is None:
        meta.pop("logged", None)
    elif meta.get("logged") != text:
        meta["logged"] = text
        self.log(text)
