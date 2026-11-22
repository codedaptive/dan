"""daily_fix_forward: a severity 3 code finding joins its zone's fix-forward for the day (spec v5.5 §9 step 7)."""
from __future__ import annotations

import sys

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def daily_fix_forward(team: Team, a, fid: str, me: str, about: str, fix: str) -> None:
    """Add finding fid to zone a.zone's fix-forward for today (fix_batch, record fix-forward/<zone>-<day>.json). The
    finding that starts it sends one REQUEST to the zone's coordinator naming the record; `about` is what the finding
    is on (a change, or work orders) and `fix` the sentence saying how the order goes up. A finding that joins it
    sends no message and writes one stderr line naming the record."""
    day = host.now()[:10]
    starts, record = host.fix_batch(team, f"{a.zone}-{day}", {"zone": a.zone, "day": day}, fid)
    if not starts:
        print(f"{fid}: joins the fix-forward in {record}", file=sys.stderr)
        return
    m = f"codeteam-land {team.manifest}"
    team.notify(host.zone_coordinator(team, a.zone), "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev 3 {a.kind} | {a.where}: {a.what}"
                + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. This is the zone's severity 3 fix-forward for {day}: every later severity 3 code "
                f"finding in {a.zone} that day joins it in {record}. {fix}. "
                f"Not real: {m} finding-drop {fid} --reason <why>.")
