"""docs_fix_forward: a comment finding joins its zone's docs-only work order (spec v5.5 §9 step 7)."""
from __future__ import annotations

import sys

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def docs_fix_forward(team: Team, a, fid: str, me: str, about: str, fix: str) -> None:
    """Add finding fid to zone a.zone's docs-only work order (fix_batch, record fix-forward/docs-<zone>.json). The
    finding that starts it tells the guard, who cuts that order, fixes its findings with comment-integrity and lands
    it: one REQUEST when someone else filed it, or, when the guard filed it himself (me is the guard), no message and
    the same text on stderr, since a message to oneself may never be delivered. `about` is what the finding is on (a
    change, or work orders) and `fix` the command the order goes up with. A finding that joins it sends no message
    and writes one stderr line naming the record."""
    starts, record = host.fix_batch(team, f"docs-{a.zone}", {"zone": a.zone}, fid)
    if not starts:
        print(f"{fid}: joins the docs-only work order in {record}", file=sys.stderr)
        return
    m = f"codeteam-land {team.manifest}"
    guard = team.c("kong", team.m.get("guard", "Kong"))
    text = (f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev {a.severity} comment | {a.where}: {a.what}"
            + (f" | belongs: {a.belongs}" if a.belongs else "") +
            f" | from {me}. This starts the zone's docs-only work order: every later comment finding in "
            f"{a.zone} joins it in {record} while any of its ids is open. {guard} cuts it, fixes its findings "
            f"with comment-integrity and lands it: {fix}. Not real: {m} finding-drop {fid} --reason <why>.")
    if me == guard:
        print(text, file=sys.stderr)
        return
    team.notify(guard, "REQUEST", text)
