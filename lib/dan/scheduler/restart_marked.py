"""The sessions marked for a restart that can be ended for it this tick."""
from dan.policy.at_input import AT_INPUT

from .constants import STOP_GRACE_S
from .real import real


def restart_marked(keys, status, pending, st, now, held=frozenset(), acts=()):
    """keys: the team's session keys; status, pending, st, now and held as plan takes them; acts: the actions
    plan returned this tick. Returns ("restart", key) for each session whose state record carries
    restart_pending and that is safe to end now: ready (idle or done, so neither starting nor between turns),
    with no real queued mail as plan sees it (ride-alongs, held mail and mail behind a no-turn episode do not
    keep it: a restart loses no mail, and nothing releases that mail while the session stays idle), not awaiting
    its turn, not in a subagent's view or holding a draft, not on hold, not held for background work (bg_until),
    not leaving (plan's test), and not already being stopped by plan this tick. keep_awake does not exempt a
    session: the mark was asked for."""
    stopping = {a[1] for a in acts if a[0] == "stop"}
    return [("restart", k) for k in keys
            if st.get(k, {}).get("restart_pending") and status.get(k) in AT_INPUT
            and k not in held and k not in stopping
            and not real(pending.get(k)) and not _held_by_record(st.get(k, {}), now)]


def _held_by_record(rec, now):
    """Its own record holds it: a turn awaited, a view or a draft, background work, or a recent /exit."""
    return bool(rec.get("awaiting_turn") or rec.get("view") or rec.get("draft_since")
                or (rec.get("bg_until") or 0) > now
                or now - (rec.get("stopping_at") or 0) < STOP_GRACE_S)
