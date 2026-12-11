from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_work(t, n, r, now, session=None):
    """The lane's ledger rows, split: (rows, active, dead, parked, queued), as lane_states judges them from the leads of
    session (the coordinator's transcript; None reads it from the registry, lazily). v2's patrol
    (lane_lines) and done_quiet_min use these classifications, and lane_lines unpacks these five; v1's patrol reads
    lane_states itself, for the lead states too."""
    return host.lane_states(t, n, r, now, session)[:5]
