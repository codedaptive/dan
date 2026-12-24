from pathlib import Path
from types import SimpleNamespace

from dan.paths.new_stored_names import NEW_STORED

from .check_seen import check_seen
from .in_flight import in_flight
from .ready import ready
from .start import start


def docs_review_seat_name(m: dict | None) -> str:
    return (m or {}).get("seats", {}).get("docs_review") or "docs-review"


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
    root = self.team.data.root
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

        return in_flight(self, status, st, now, meta, s, SimpleNamespace(docs_done=done), root)[1]
    if status.get(s.key, "absent") == "absent":
        return start(self, s, st, now, job["id"])
    if ready(status, st, s.key, now):
        body = (f"docs review {job['id']}: commit {commit}; squash {job['squash']}; "
                f"write your report to {report}; its last line is GOOD or FIX")
        mid = self.store.add("general", NEW_STORED.sender, "REQUEST", s.display, s.key, body)
        meta.update(job=job, mid=mid, key=s.key, seen=False, stale=None, away=False)
        self.deliver(s, mid, st)
        check_seen(self, meta, st)
    return None


def docs_review(self, status: dict, st: dict, now: float) -> None:
    """Dispatch one landed docs commit at a time without blocking the loop."""
    try:
        if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
            return
        queue = self.ports.docs_queue()
        if not hasattr(queue, "docs_review_on"):
            raise AttributeError("docs queue lacks docs_review_on")
        manifest = self.team.data.manifest or {}
        if not queue.docs_review_on(manifest):
            return
        for method in ("docs_landed", "record_docs_review"):
            if not hasattr(queue, method):
                raise AttributeError(f"docs queue lacks {method}")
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
