from __future__ import annotations

from dan.policy.ledger import has_live_lead, parse_rows, split_rows, tree_tokens
from dan.timefmt.epoch import iso_epoch

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_states(t, n, r, now, session=None):
    """The lane's ledger rows, split: (rows, active, dead, parked, queued, states). states maps each row's name to its
    lead_states list, for every row _row_waits does not skip; the patrol names each lead from it.

    Skipped, in none of active, dead or parked: a row _row_waits names (queued, which only queued holds; an awaited
    feature as a stage token, judged as below once push-up clears it; a 'waits for' stage or any other WAIT_STAGE
    stage; a work order the landing tool holds), on every team.

    The rest are judged by their leads' records, read from the helpers of session (the coordinator's transcript as it
    runs now; None reads it from the registry lazily, only once a judged row names an agent- lead), never by a quiet
    tree or the processes in it: only a record of its end shows a lead dead (SPEC-api-retry-wait §4.4, §4.6). A lead
    in the retry wait, blocked, quiet or not found makes the row active. Else a dead lead makes it dead at any age
    while its tree exists (the work there is resumed or closed, and the patrol's DEAD LEAD line names it every round
    until then); with no tree it is parked once the newest dead lead's last entry is a day or more old (nothing is
    left to resume). Leads that all handed back
    leave it in no list (the patrol names the return). A row with no lead token but a tree is active. A row with
    neither is active while its order is under a day old, else parked."""
    led = host.lane_ledger_dir(t, n, r) / ".ledger.md"
    rows = parse_rows(led.read_text(errors="ignore")) if led.exists() else []
    lane = split_rows(rows, _evidence(t, n, rows, now, session), now, iso_epoch=iso_epoch)
    return lane.rows, lane.active, lane.dead, lane.parked, lane.queued, lane.states


def _evidence(t, n, rows, now, session):
    unread = session is None
    waits = host.awaited(t, n)
    for name, stage, wts in rows:
        if host._row_waits(t, n, (name, stage, wts), waits):
            continue
        if unread and any(x.strip().startswith("agent-") for x in wts.split(",")):
            session, unread = host.load_json(host.registry_file(t), {}).get(n, {}).get("transcript"), False
        leads = host.lead_states(wts, session)
        tree = not has_live_lead(leads) and host._lead_paths(t, n, tree_tokens(wts))
        age = host._order_age_min(t, n, name, now) if not leads and not tree else None
        yield name, leads, bool(tree), age
