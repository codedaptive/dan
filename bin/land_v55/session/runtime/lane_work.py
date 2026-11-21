from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_work(t, n, r, now):
    """The lane's ledger rows, split: (rows, active, dead, parked, queued). active also holds a
    past-queued row with no worktree whose order is under a day old. A non-queued row with
    an awaited feature as a [A-Za-z0-9._-]+ stage token is skipped before worktree judgment:
    it is neither active, dead, parked nor queued. Both patrols use these classifications.
    Once push-up clears the feature, the row is judged by its worktree and order. In a v5 team
    a row whose stage starts with a WAIT_STAGE word is skipped the same way, and so is a row whose work order the
    landing tool holds (_landing_holds)."""
    rows = []
    led = host.lane_ledger_dir(t, n, r) / ".ledger.md"
    if led.exists():
        for line in led.read_text(errors="ignore").splitlines():
            parts = [x.strip() for x in line.split("·")]
            if len(parts) == 3:
                rows.append(parts)
    active, dead, parked = [], [], 0
    waits = host.awaited(t, n)
    v5 = host.landing(t)
    for name, stage, wts in rows:
        if stage == "queued":
            continue
        if waits.intersection(host.re.findall(r"[A-Za-z0-9._-]+", stage)) or (v5 and host.WAIT_STAGE.match(stage)):
            continue
        ps = host._lead_paths(t, n, [w for w in wts.split(",") if w and w != "-"])
        if not ps:
            # No worktree to judge, so never a DEAD LEAD. A lead just started is open work: active keeps
            # done_quiet_min at None (so swap_out will not /exit the lane for its slot), keeps the patrol's
            # IDLE WITH WORK quiet, and counts toward SERIAL's running leads. The order's mtime says when
            # it was written, not that the lead is alive, so a lead that died soon after starting counts
            # as active until its order is a day old. No order (missing, or named differently from the
            # row): parked, as for an old row nobody closed.
            age = host._order_age_min(t, n, name, now)
            if age is not None and age < 24 * 60:
                active.append(name)
            else:
                parked += 1
            continue
        if v5 and any(host._landing_holds(t, x) for x in ps):
            continue
        ages = [(now - host._last_activity(x)) / 60 for x in ps]
        if any(host._someone_inside(x) for x in ps) or any(a < host.PATROL_DEAD_MIN for a in ages):
            active.append(name)
        elif ages and min(ages) < 24 * 60:
            dead.append(name)          # went quiet in the last day: a lead that died
        else:
            parked += 1                # an old row nobody closed
    queued = [x[0] for x in rows if x[1] == "queued"]
    return rows, active, dead, parked, queued
