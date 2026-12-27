"""queue_docs_job: the docs job of a published squash, none for the docs seat's own squash (SPEC v5.5 §26 step 1)."""

from __future__ import annotations

import json

from dan.landing.approval.docs_seat_approved import docs_seat_approved
from dan.landing.documents.docs_request import docs_request
from dan.landing.shared.commands import REFUSED, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def queue_docs_job(ports: LandingPorts, team: Team, rec: dict, target: str, row: dict) -> None:
    """Append the docs job of rec's squash, published at target, to the team's docs queue, unless the squash is the
    docs seat's own, identified by a `docs:<request>` zone, a docs seat approval at its commit, or a request trailer
    naming a live docs cut. Record that squash as landed at its review commit, else target. The publish has moved
    base already, so it never raises: a failure is one stderr line."""
    try:
        if (
            str(rec.get("zone", "")).startswith("docs:")
            or docs_seat_approved(ports, team, rec["commit"])
            or (rec.get("request") and docs_request(ports, team, "docs:" + rec["request"].removeprefix("rwt-")))
        ):
            ports.docs_queue().record_docs_landed(team.root, rec["change_id"], rec.get("review_commit", target))
            return
        ports.docs_queue().append_docs_job(team.root, rec["change_id"], row.get("landed", target), row.get("wos", []), rec["changed"])
    except Exception as e:
        ports.error(f"docs job for {rec['change_id']} not queued: {e}")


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
