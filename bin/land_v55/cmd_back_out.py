"""cmd_back_out: take every member off the landing in flight and put integration back on its base (SPEC v5.5 §11,
"On request, after a G6 split")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_back_out(team: Team, a: object) -> None:
    """Back the landing in flight out (SPEC v5.5 §11, "On request, after a G6 split"). Each --hold is paired in order
    with a --because; a count that differs, or a blank reason, is a usage error (exit 2) before anything moves. Under
    the landing lock: with no landing record it is refused (exit 5), and so it is with a record marked "g7_started"
    (g7-run marks it), with nothing moved or recorded. Then every --hold is resolved (hold_target): an unknown
    change, or one that is no zone's squash out, exits 5 with nothing moved or recorded. Integration then goes back on
    the record's base (reset_batch, step "back-out"), which removes the landing record and records the position; only
    after it returns is each hold recorded as land-hold records it (save_hold, released by
    `land-hold <change> --release`), so a reset that fails records no hold. Approvals are not touched. One line is
    printed per member that left, with its change ID and the position."""
    host.require_v55("back-out", team)
    holds = _holds(a)
    with host.Lock(team):
        path = team.dir / host.LANDING_FILE
        if not path.is_file():
            host.die("back-out: no landing in flight")
        rec = host.json.loads(path.read_text())
        if rec.get("g7_started"):
            host.die("back-out: the landing's G7 has started")
        cfg = host.jj_config(team)
        targets = [(*host.hold_target(team, change, cfg, what=f"back-out --hold {change}"), because)
                   for change, because in holds]
        with host.jj_failures("back-out"):
            position = host.reset_batch(team, rec, host.integration_folder(team, cfg), cfg, step="back-out")
        for change_id, zone, because in targets:
            host.save_hold(team, change_id, zone, because)
    for member in host.landing_members(rec):
        print(f"{member['change_id']}: backed out, integration at {position}")


def _holds(a: object) -> list[tuple[str, str]]:
    """The (change, reason) pairs, in the order given; exit 2 on a count that differs or a blank reason."""
    changes, reasons = a.hold or [], a.because or []
    if len(changes) != len(reasons) or not all(r.strip() for r in reasons):
        host.die("back-out: give each --hold <change> its own --because '<reason>'", 2)
    return [(change, because.strip()) for change, because in zip(changes, reasons)]
