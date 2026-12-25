"""The scheduling rules as a pure function: one tick's actions from the sessions' states."""
from dan.model.scheduler import READY, START_GRACE_S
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
    """sessions: [(key, kind)]; status: key -> absent|idle|done|working|blocked|unknown;
    pending: key -> [(mid, ts_epoch[, kind[, ride]])] oldest first; st: key -> dict (state_since,
    starting_at, delivered_at, awaiting_turn, last_mids, alerted, view: the subagent whose view its pane
    shows, draft_since: since when its input box has held unsent text, all set by Runtime.screen_hold;
    prompt_since: when the loop first saw its permission question, restarted at each No not confirmed by the
    question going away, cleared by a read that shows no question, by an unreadable read and by a read that
    shows the exit dialog or a Codex trust prompt, set by Runtime.screen_hold and
    Runtime.permission_no; prompt_first_seen: when the loop first saw it, never restarted by a No, the duration
    codeteam2 status shows);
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
    # Only real mail starts, wakes or keeps a session; ride-along mail just waits for the next prompt.
    pending = {k: real(v) for k, v in all_pending.items() if real(v)}
    # A session found with background work running when it was to be ended for idleness (a training run,
    # a long build) is left alone until bg_until (aimodel, 2026-10-28: an idle exit stopped a lane's
    # background work).
    bg = lambda k: (g(k, "bg_until") or 0) > now
    # A session whose stop the identity check refused waits for stop_retry_at (Runtime.stop backs off); the swap,
    # the over-cap pass and idle exit pass it over until then, as they pass over bg.
    retrying = lambda k: (g(k, "stop_retry_at") or 0) > now
    # A lane whose pane shows a subagent's view, or whose input box holds unsent text, refuses /exit
    # (Runtime.stop). The swap and the over-cap pass skip it and take the next idle lane, and idle exit skips
    # it. It keeps its slot while the view or the draft lasts.
    # A lane in `held` (the user's hold, team/held/<key>) is passed over the same way: `pending` above drops
    # its mail, so it would look mail-free, and Runtime.stop does not check the hold. It stays counted in
    # awake/n_awake, so when every idle lane is on hold or refuses /exit, the waiting lane waits.
    viewed = lambda k: bool(g(k, "view"))
    drafted = lambda k: bool(g(k, "draft_since"))
    # A delivered /compact shows in the transcript only when the compaction ends: it gets the longer wait.
    grace = lambda k: COMPACT_GRACE_S if g(k, "compacting") else TURN_GRACE_S
    st = {k: (v if k not in held else {**v, "wake_requested": None}) for k, v in st.items()}
    starting = {k for k in kinds if status.get(k) == "absent" and now - (g(k, "starting_at") or 0) < START_GRACE_S}
    # Sent /exit recently (or a forced stop answered its exit question with Exit and stop tasks) and still
    # there: leaving. Not counted against the cap, never stopped twice.
    leaving = {k for k in kinds if status.get(k, "absent") != "absent" and now - (g(k, "stopping_at") or 0) < STOP_GRACE_S}
    # Claude's question whether to stop its background work is answered by confirm_exit; the answer depends on
    # stop_reason. A pending stop (its /exit not yet confirmed) is looked at on each blocked tick: confirm_exit
    # keeps it pending while its read shows no dialog and its stopping_at is under STOP_GRACE_S old, since the
    # dialog can show a moment after the /exit. Each blocked episode also calls it once (dialog_checked), but it
    # reads and sends nothing for a session with no pending stop, or with a pending stop whose record holds no identity: that dialog is left for a person.
    for k in kinds:
        if status.get(k) == "blocked" and (g(k, "stopping_at") and not g(k, "exit_confirmed")
                                           or g(k, "dialog_checked") != g(k, "state_since")):
            acts.append(("confirm_exit", k))

    # Staff not running start without a cap when they have mail or a wake was asked for (the missing-agent check's
    # resume asks for one); a held session's wake is cleared above, so the hold carries.
    acts += [("start", k) for k in staff_starts(sessions, status, pending, st, starting)]

    # Lanes: wake by oldest mail, up to the cap; at the cap, make room once per tick.
    awake = [k for k, kind in sessions if kind == "lane" and k not in leaving
             and (status.get(k, "absent") != "absent" or k in starting)]
    # A lane waits for a start when it has mail, or when someone asked for it (`codeteam2 launch`).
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
                             if v not in held and status.get(v) in READY and not pending.get(v) and not bg(v)
                             and not retrying(v) and not viewed(v) and not drafted(v)
                             and now - g(v, "state_since", now) >= swap_idle_min * 60)
            if victims:
                acts.append(("stop", victims[0][1], "swap"))
                stopped = True
    # No swap could be made: name the wait once it is long and a lane keeps its slot for background work.
    acts += starving_lane(waiting, acts, awake, st, now, swapping=stopped)

    # Over the cap (a lane started with launch --now, or the cap lowered): idle lanes go, oldest idle first.
    running = [k for k in awake if k not in starting]
    excess = len(running) - cap
    if excess > 0 and not stopped:
        idle = sorted((g(v, "state_since", now), v) for v in running
                      if v not in held and status.get(v) in READY and not pending.get(v) and not bg(v)
                      and not retrying(v) and not viewed(v) and not drafted(v)
                      and now - g(v, "state_since", now) >= swap_idle_min * 60)
        for _, v in idle[:excess]:
            acts.append(("stop", v, "swap"))

    # Idle a long time with nothing waiting: end it (idle_exit_h, default 1 h: IDLE_EXIT_H). Its cache is cold by
    # then, so this costs no tokens; it frees the process. Never the sessions the user talks to, nor one mid-clear.
    if idle_exit_min:
        stopping = {a[1] for a in acts if a[0] == "stop"}
        for k in kinds:
            if k in stopping or k in leaving or k in starting or k in keep_awake or k in held or bg(k) \
                    or retrying(k) or viewed(k) or drafted(k) or g(k, "idle_clear"):
                continue
            if status.get(k) in READY and not pending.get(k) and not g(k, "awaiting_turn") \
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
        if (s in READY or k in between_turns) and pending.get(k) and k not in leaving:
            if g(k, "starting_at") and not g(k, "first_turn_seen") and now - g(k, "starting_at") < START_GRACE_S:
                # Not proven yet. A session ready and quiet for READY_STABLE_S, well after its start, has run
                # its first turn too (a resumed session's short turn can pass uncounted by herdr while it is
                # still being detected: restart test, 2026-10-26); "a moment" idle before the turn is not that.
                if not (now - g(k, "state_since", now) >= READY_STABLE_S and now - g(k, "starting_at") >= 2 * READY_STABLE_S):
                    continue
            if g(k, "awaiting_turn") and (now - (g(k, "delivered_at") or 0) < grace(k) or last_mids(st.get(k, {}))):
                continue        # still waiting for the turn, or the last prompt waits for it or is put back first
            # Gather only for a session idle long enough that its cache has gone cold (a costly wake,
            # worth sharing); one that just ended its turn is prompted at once (factory smoke run,
            # 2026-10-25: gathering on every hop made the run 55% slower).
            warm = now - g(k, "state_since", now) < warm_s
            mids = bundle(all_pending[k], now, 0 if warm else gather_s)
            if mids:
                acts.append(("deliver", k, mids))

    # A delivered prompt that never started a turn: put it back (up to 3 tries), then hold it and open the
    # session's no-turn episode (its mail waits for a change in the session; one NOTE and one notice per
    # episode). Only a session herdr shows ready: one herdr shows working, between turns or not, is never typed
    # into again, however long its turn runs; tick counts the prompt taken at the first herdr state_change_seq
    # move, status change or completed turn after the delivery.
    for k in kinds:
        mids = last_mids(st.get(k, {}))
        if g(k, "awaiting_turn") and mids and now - (g(k, "delivered_at") or 0) >= grace(k) \
                and status.get(k) in READY:
            acts.append(("redeliver", k, mids))

    # Blocked too long: say so once.
    for k in kinds:
        if status.get(k) == "blocked" and not g(k, "alerted") and k not in leaving:
            mins = (now - g(k, "state_since", now)) / 60
            if mins >= blocked_alert_min:
                acts.append(("alert", k, round(mins, 1)))
    return acts
