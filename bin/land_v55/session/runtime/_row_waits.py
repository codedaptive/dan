from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _row_waits(t, n, row, waits, v5) -> bool:
    """Whether the patrol skips a ledger row (name, stage, trees) before judging its leads: a queued row; a row with an
    awaited feature (waits) as a [A-Za-z0-9._-]+ stage token; on any team, a stage starting 'waits for'; in a v5 team,
    a row whose stage starts with a WAIT_STAGE word, or whose work order the landing tool holds (_landing_holds) on
    one of its trees."""
    _, stage, wts = row
    if stage == "queued" or waits.intersection(host.re.findall(r"[A-Za-z0-9._-]+", stage)):
        return True
    if host.re.match(r"waits\s+for\b", stage, host.re.I):
        return True
    if not v5:
        return False
    return bool(host.WAIT_STAGE.match(stage)) or any(
        host._landing_holds(t, x) for x in host._lead_paths(t, n, [w for w in wts.split(",") if w and w != "-"]))
