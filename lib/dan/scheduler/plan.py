"""The scheduling rules as a pure function: one tick's actions from the sessions' states."""
from dan.model.scheduler import START_GRACE_S
from dan.policy.at_input import AT_INPUT
from dan.policy.staff_starts import staff_starts
from dan.policy.starving_lane import starving_lane

from .bundle import bundle
from .constants import (
    COMPACT_GRACE_S,
    GATHER_S,
    READY_STABLE_S,
    STOP_GRACE_S,
    TURN_GRACE_S,
    WARM_S,
)
from .last_mids import last_mids
from .real import real


def plan(sessions, status, pending, st, now, cap, swap_idle_min, blocked_alert_min, gather_s=GATHER_S,
         warm_s=WARM_S, held=frozenset(), idle_exit_min=0, keep_awake=frozenset(), between_turns=frozenset()):
    """sessions: [(key, kind)]; status: key -> absent|idle|done|error|working|blocked|unknown;
    pending: key -> [(mid, ts_epoch[, kind[, ride]])] oldest first; st: key -> dict (state_since,
    starting_at, delivered_at, awaiting_turn, last_mids, slash_sent (never redelivered), alerted, view: the subagent whose view the seat shows);
    held: sessions the user put on hold (never started or prompted; their mail waits); idle_exit_min: a session idle this long with
    nothing waiting is ended (0: never), except those in keep_awake; between_turns: sessions herdr shows
    working whose own turn has ended (a background lead keeps herdr's status at working): they take a
    delivery, when no earlier prompt waits for its turn, like a ready session, and nothing else (no idle exit, no
    swap, no redelivery: a prompt already typed waits for their next turn). Returns actions:
    ("start", key), ("deliver", key, (mid, ...)), ("redeliver", key, (mid, ...)),
    ("stop", key, "swap" | "idle"), ("confirm_exit", key), ("alert", key, minutes),
    ("starve", key, minutes, holders)."""
    acts = []
    kinds = dict(sessions)
    g = lambda k, f, d=None: st.get(k, {}).get(f, d)
    all_pending = {k: v for k, v in pending.items() if k not in held}
    pending = {k: real(v) for k, v in all_pending.items() if real(v)}
    bg = lambda k: (g(k, "bg_until") or 0) > now
    viewed = lambda k: bool(g(k, "view"))
    grace = lambda k: COMPACT_GRACE_S if g(k, "compacting") else TURN_GRACE_S
    unproven = lambda k: () if g(k, "slash_sent") else last_mids(st.get(k, {}))
    st = {k: (v if k not in held else {**v, "wake_requested": None}) for k, v in st.items()}
    starting = {k for k in kinds if status.get(k) == "absent" and now - (g(k, "starting_at") or 0) < START_GRACE_S}
    leaving = {k for k in kinds if status.get(k, "absent") != "absent" and now - (g(k, "stopping_at") or 0) < STOP_GRACE_S}
    for k in kinds:
        if status.get(k) == "blocked" and (g(k, "stopping_at") and not g(k, "exit_confirmed")
                                           or g(k, "dialog_checked") != g(k, "state_since")):
            acts.append(("confirm_exit", k))

    # Staff not running start without a cap when they have mail or a wake was asked for (the missing-agent check's
    # resume asks for one); a held session's wake is cleared above, so the hold carries.
    acts += [("start", k) for k in staff_starts(sessions, status, pending, st, starting)]

    awake = [k for k, kind in sessions if kind == "lane" and k not in leaving
             and (status.get(k, "absent") != "absent" or k in starting)]
    def first(k):
        return pending[k][0][1] if pending.get(k) else g(k, "wake_requested")
    waiting = sorted((first(k), k) for k, kind in sessions
                     if kind == "lane" and status.get(k) == "absent" and k not in starting
                     and (pending.get(k) or g(k, "wake_requested")))
    n_awake = len(awake)
    stopped = False
    for _, k in waiting:
        if n_awake < cap:
            acts.append(("start", k))
            n_awake += 1
        elif not stopped:
            victims = sorted((g(v, "state_since", now), v) for v in awake
                             if v not in held and status.get(v) in AT_INPUT and not pending.get(v) and not bg(v)
                             and not viewed(v)
                             and now - g(v, "state_since", now) >= swap_idle_min * 60)
            if victims:
                acts.append(("stop", victims[0][1], "swap"))
                stopped = True
    # No swap could be made: name the wait once it is long and a lane keeps its slot for background work.
    acts += starving_lane(waiting, acts, awake, st, now, swapping=stopped)

    running = [k for k in awake if k not in starting]
    excess = len(running) - cap
    if excess > 0 and not stopped:
        idle = sorted((g(v, "state_since", now), v) for v in running
                      if v not in held and status.get(v) in AT_INPUT and not pending.get(v) and not bg(v)
                      and not viewed(v)
                      and now - g(v, "state_since", now) >= swap_idle_min * 60)
        for _, v in idle[:excess]:
            acts.append(("stop", v, "swap"))

    if idle_exit_min:
        stopping = {a[1] for a in acts if a[0] == "stop"}
        for k in kinds:
            if k in stopping or k in leaving or k in starting or k in keep_awake or k in held or bg(k) \
                    or viewed(k) or g(k, "idle_clear"):
                continue
            if status.get(k) in AT_INPUT and not pending.get(k) and not g(k, "awaiting_turn") \
                    and now - g(k, "state_since", now) >= idle_exit_min * 60:
                acts.append(("stop", k, "idle"))

    # Deliveries: one prompt per turn carrying everything queued (see bundle; held mail is not in pending
    # until the loop releases it, and a session with an open no-turn episode has none in pending either: see
    # tick; nor has one whose mail waits behind a loop refresh in progress: see tick), only to a ready
    # session, and not before its first turn (its startup prompt) has run: herdr can show a fresh
    # session idle for a moment before that turn starts, and a prompt typed then is lost (seen in
    # the smoke run, 2026-10-24).
    for k in kinds:
        s = status.get(k)
        if (s in AT_INPUT or k in between_turns) and pending.get(k) and k not in leaving:
            if g(k, "starting_at") and not g(k, "first_turn_seen") and now - g(k, "starting_at") < START_GRACE_S:
                # Not proven yet. A session ready and quiet for READY_STABLE_S, well after its start, has run
                # its first turn too (a resumed session's short turn can pass uncounted by herdr while it is
                # still being detected: restart test, 2026-10-26); "a moment" idle before the turn is not that.
                if not (now - g(k, "state_since", now) >= READY_STABLE_S and now - g(k, "starting_at") >= 2 * READY_STABLE_S):
                    continue
            if g(k, "awaiting_turn") and (now - (g(k, "delivered_at") or 0) < grace(k) or unproven(k)):
                continue
            # Gather only for a session idle long enough that its cache has gone cold (a costly wake,
            # worth sharing); one that just ended its turn is prompted at once (factory smoke run,
            # 2026-10-25: gathering on every hop made the run 55% slower).
            warm = now - g(k, "state_since", now) < warm_s
            mids = bundle(all_pending[k], now, 0 if warm else gather_s)
            if mids:
                acts.append(("deliver", k, mids))

    for k in kinds:
        mids = unproven(k)
        if g(k, "awaiting_turn") and mids and now - (g(k, "delivered_at") or 0) >= grace(k) \
                and status.get(k) in AT_INPUT:
            acts.append(("redeliver", k, mids))

    # Blocked too long: say so once.
    for k in kinds:
        if status.get(k) == "blocked" and not g(k, "alerted") and k not in leaving:
            mins = (now - g(k, "state_since", now)) / 60
            if mins >= blocked_alert_min:
                acts.append(("alert", k, round(mins, 1)))
    return acts
