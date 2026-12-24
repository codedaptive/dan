"""docs_seat_commit: whether a published squash is the docs seat's own commit (SPEC v5.5 §26 step 1)."""

from __future__ import annotations

import json
from pathlib import Path

from dan.landing.documents.docs_seat_refusal import DOCS_SUBJECT
from dan.landing.documents.squash import squash_source
from dan.landing.shared.commands import GATE, REFUSED, die, git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_seat_commit(ports: LandingPorts, folder: Path, commit: str) -> bool:
    """True when every commit of the squash's S^1..source range has a subject starting `docs: follow squash `. It
    runs after the publish, so it never raises: False with one stderr line when the commits cannot be read."""
    try:
        parents, message = ports.commit_header(folder, commit)
        source = squash_source(parents, message)
        log = ports.history_git(["log", "--format=%s", f"{parents[0]}..{source}"], folder).stdout
    except Exception as e:
        ports.error(f"docs seat check of {commit[:12]} not read: {e}")
        return False
    subjects = log.splitlines()
    return bool(subjects) and all(subject.startswith(DOCS_SUBJECT) for subject in subjects)


def queue_docs_job(ports: LandingPorts, team: Team, rec: dict, target: str, row: dict, folder: Path) -> None:
    """Append the docs job of rec's squash, published at target, to the team's docs queue, unless the squash is the
    docs seat's own commit (docs_seat_commit), which is recorded as landed (record_docs_landed) at its review commit,
    else target. A row with no wos means squash_wos could not read the squash's source
    commits and said so, so the job is queued without that check. The publish has moved base already, so it never
    raises: a failure is one stderr line."""
    try:
        if "wos" in row and docs_seat_commit(ports, folder, rec["commit"]):
            ports.docs_queue().record_docs_landed(team.root, rec["change_id"], rec.get("review_commit", target))
            return
        ports.docs_queue().append_docs_job(team.root, rec["change_id"], target, row.get("wos", []), rec["changed"])
    except Exception as e:
        ports.error(f"docs job for {rec['change_id']} not queued: {e}")


_HOLDS = ("never", "promote", "publish")


def docs_hold(ports: LandingPorts, team: Team, sha: str) -> None:
    """Refuse (exit 5) a docs_hold other than never, promote or publish. With promote or publish, exit 3 while a
    pending docs job's commit is sha or an ancestor of it; a review fix job or a commit git does not know holds
    nothing. Release moves candidate and main together, so either value holds it."""
    hold = (team.m.get("land") or {}).get("docs_hold", "never")
    if hold not in _HOLDS:
        die(ports, f"release refused: [land] docs_hold = {hold!r} is not one of {', '.join(_HOLDS)}", REFUSED)
    if hold == "never":
        return
    waiting = [
        str(job["id"])
        for job in ports.docs_queue().pending_docs_jobs(team.root)
        if job.get("kind") != "fix"
        and git(ports, team.repo, "merge-base", "--is-ancestor", job["commit"], sha, check=False).returncode == 0
    ]
    if waiting:
        die(ports,
            f"release {sha} waits: docs jobs {', '.join(waiting)} at or before it are not done "
            f"(docs_hold = {hold}); release again once the docs queue reaches it",
            GATE,
        )


def cmd_docs_next(ports: LandingPorts, team: Team, a: object) -> None:
    """Print docs_next's answer for the team as JSON, `null` when no job is pending."""
    ports.output(json.dumps(ports.docs_queue().docs_next(team.root)))


def cmd_docs_done(ports: LandingPorts, team: Team, a: object) -> None:
    """Mark the docs queue done through job a.id; refused (exit 5) when no job has that id."""
    try:
        ports.docs_queue().docs_done(team.root, a.id)
    except ValueError as e:
        die(ports, f"docs-done refused: {e}", REFUSED)


def cmd_docs_review_count(ports: LandingPorts, team: Team, a: object) -> None:
    """Print `docs-review N: GOOD g, FIX f`, or `no docs reviews` when no row has either verdict; blank or
    unparseable lines are skipped."""
    path = team.root / "land" / "docs-review.jsonl"
    counts = {"GOOD": 0, "FIX": 0}
    for line in ports.files.read_text(path).splitlines() if ports.files.exists(path) else []:
        try:
            verdict = json.loads(line).get("verdict")
        except (ValueError, AttributeError):
            continue
        if verdict in counts:
            counts[verdict] += 1
    total = counts["GOOD"] + counts["FIX"]
    ports.output(f"docs-review {total}: GOOD {counts['GOOD']}, FIX {counts['FIX']}" if total else "no docs reviews")
