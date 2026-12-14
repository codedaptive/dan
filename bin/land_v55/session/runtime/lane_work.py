from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_work(t, n, r, now, session=None):
    """The lane's ledger rows, split: (rows, active, dead, parked, queued), as lane_states judges them from the leads of
    session (the coordinator's transcript; None reads it from the registry, lazily). done_quiet_min uses the
    classifications. The v2 ledger checks whether any rows exist. Both patrols use lane_states directly for the lead states."""
    return host.lane_states(t, n, r, now, session)[:5]
