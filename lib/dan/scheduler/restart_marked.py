"""The restarts of marked sessions, merged into the tick's actions."""
from dan.policy.at_input import AT_INPUT

from .constants import STOP_GRACE_S
from .real import real

_RESTART_DEADLINE_S = 3600


def restart_marked(keys, status, pending, st, now, turn_ends, held=frozenset(), acts=()):
    """keys: the team's session keys; status, pending, st, now and held as plan takes them; turn_ends: the
    sessions whose turn ended this tick; acts: the actions plan returned. A session is marked when its state
    record carries restart_pending; a mark without restart_marked_at is stamped now. Returns acts without the
    "deliver" and "start" actions of each restarting session, then ("restart", key, reason, dropped_mids) for
    each, dropped_mids being the mids of its removed "deliver" actions.

    Reason "sleep": the session is safe to end: ready (idle or done, so neither starting nor between turns),
    with no real queued mail as plan sees it (ride-alongs, held mail and mail behind a no-turn episode do not
    keep it: a restart loses no mail, and nothing releases that mail while the session stays idle), not awaiting
    its turn, not in a subagent's view, not held for background work (bg_until) and not leaving (plan's test).
    Reason "asked": else, its turn ended an hour or more after the mark and it is neither absent nor leaving;
    queued mail, background work, an awaited turn and a view do not keep it.
    A session on hold, or already being stopped by plan this tick, is not restarted. keep_awake does not
    exempt a session: the mark was asked for."""
    marked = [k for k in keys if st.get(k, {}).get("restart_pending")]
    for k in marked:
        if st[k].get("restart_marked_at") is None:
            st[k]["restart_marked_at"] = now
    barred = set(held) | {a[1] for a in acts if a[0] == "stop"}
    restarting = {k: why for k in marked
                  if k not in barred and (why := _reason(st[k], status.get(k), pending.get(k), k in turn_ends, now))}
    return _merge(acts, restarting)


def _reason(rec, status, mail, turn_ended, now):
    """Why this marked session restarts now, or None."""
    if status in AT_INPUT and not real(mail) and not _held_by_record(rec, now):
        return "sleep"
    marked_at = rec["restart_marked_at"]
    if (turn_ended and status != "absent" and not _leaving(rec, now)
            and isinstance(marked_at, (int, float)) and now - marked_at >= _RESTART_DEADLINE_S):
        return "asked"
    return None


def _merge(acts, restarting):
    dropped = {k: [] for k in restarting}
    kept = []
    for act in acts:
        if act[0] not in ("deliver", "start") or act[1] not in dropped:
            kept.append(act)
        elif act[0] == "deliver":
            dropped[act[1]].extend((act[2],) if isinstance(act[2], int) else act[2])
    return kept + [("restart", k, why, tuple(dropped[k])) for k, why in restarting.items()]


def _held_by_record(rec, now):
    """Its own record holds it: a turn awaited, a view, background work, or a recent /exit."""
    return bool(rec.get("awaiting_turn") or rec.get("view")
                or (rec.get("bg_until") or 0) > now
                or _leaving(rec, now))


def _leaving(rec, now):
    return now - (rec.get("stopping_at") or 0) < STOP_GRACE_S
