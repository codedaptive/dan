"""The session transcript the patrol hands v1.lane_states and v1.lane_work for a lane."""


def lane_session(st, n) -> str:
    """Lane n's current session transcript (st[n]["transcript"]), or "" when it has none, never None.
    v1.lane_states (bin/land_v55/session/runtime/lane_states.py) reads v1's registry only on None, and the registry may
    name an earlier session; the patrol judges a lead only by the coordinator's current session
    (SPEC-api-retry-wait-2026-12-02 §4.6). With "", v1 reads no registry, its leads are not found and a row with a lead is
    active, never dead."""
    return st.get(n, {}).get("transcript") or ""
