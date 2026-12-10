from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

# A lead state that shows the lead may still be working: the row is active, and no new lead starts in its folder.
_ALIVE = {"retry wait", "blocked", "quiet", "not found"}


def lane_states(t, n, r, now, session=None):
    """The lane's ledger rows, split: (rows, active, dead, parked, queued, states). states maps each row's name to its
    lead_states list, for every row _row_waits does not skip; the patrol names each lead from it.

    Skipped, in none of active, dead or parked: a row _row_waits names (queued, which only queued holds; an awaited
    feature as a stage token, judged as below once push-up clears it; on any team, a 'waits for' stage; in a v5 team,
    a WAIT_STAGE stage or a work order the landing tool holds).

    The rest are judged by their leads' records, read from the helpers of session (the coordinator's transcript as it
    runs now; None reads it from the registry lazily, only once a judged row names an agent- lead), never by a quiet
    tree or the processes in it: only a record of its end shows a lead dead (SPEC-api-retry-wait §4.4, §4.6). A lead
    in the retry wait, blocked, quiet or not found makes the row active. Else a dead lead makes it dead at any age
    while its tree exists (the work there is resumed or closed, and the patrol's DEAD LEAD line names it every round
    until then); with no tree it is parked once the newest dead lead's last entry is a day or more old (nothing is
    left to resume). Leads that all handed back
    leave it in no list (the patrol names the return). A row with no lead token but a tree is active. A row with
    neither is active while its order is under a day old, else parked."""
    unread = session is None       # the registry is read only for a row with a lead to look for
    rows = []
    led = host.lane_ledger_dir(t, n, r) / ".ledger.md"
    if led.exists():
        for line in led.read_text(errors="ignore").splitlines():
            parts = [x.strip() for x in line.split("·")]
            if len(parts) == 3:
                rows.append(parts)
    active, dead, parked, states = [], [], 0, {}
    waits, v5 = host.awaited(t, n), host.landing(t)
    for name, stage, wts in rows:
        if host._row_waits(t, n, (name, stage, wts), waits, v5):
            continue
        if unread and any(x.strip().startswith("agent-") for x in wts.split(",")):
            session, unread = host.load_json(host.registry_file(t), {}).get(n, {}).get("transcript"), False
        states[name] = leads = host.lead_states(wts, session)
        judged = _judge(t, n, name, wts, leads, now)
        if judged == "active":
            active.append(name)
        elif judged == "dead":
            dead.append(name)
        elif judged == "parked":
            parked += 1
    queued = [x[0] for x in rows if x[1] == "queued"]
    return rows, active, dead, parked, queued, states


def _judge(t, n, name, wts, leads, now):
    """"active", "dead", "parked" or None (every lead handed back) for one row, by the rule in lane_states."""
    kinds = {lead[1] for lead in leads}
    if kinds & _ALIVE:
        return "active"
    tree = host._lead_paths(t, n, [w for w in wts.split(",") if w and w != "-"])
    if "dead" in kinds:
        if tree:
            return "dead"              # its folder holds the work to resume or close
        newest = max(host.datetime.fromisoformat(lead[3].replace("Z", "+00:00")).timestamp()
                     for lead in leads if lead[1] == "dead")
        return "dead" if now - newest < 24 * 3600 else "parked"
    if kinds:
        return None
    if tree:
        return "active"                # a tree and no lead to read
    # A lead just started is open work: active keeps done_quiet_min at None (so swap_out will not /exit the lane for
    # its slot), keeps the patrol's IDLE WITH WORK quiet, and counts toward SERIAL's running leads. The order's mtime
    # says when it was written, not that the lead is alive, so the row stays active only until its order is a day
    # old. No order (missing, or named differently from the row): parked, as for an old row nobody closed.
    age = host._order_age_min(t, n, name, now)
    return "active" if age is not None and age < 24 * 60 else "parked"
