"""codeteam2 restart-when-safe: mark sessions to be restarted fresh once that is safe.

The command only records `restart_pending` and `restart_marked_at` (kept from the first mark) in the team's
state; it types nothing and sends no mail. Ending a session now could cut off its work in hand, its unread mail
or its background agents, so the loop does the restart: it ends a marked session once it is idle with no queued
mail and no background work, or at its first turn end an hour after the mark, and the session starts fresh on
its next message. `all` marks every session except the designers, which the user talks to; a designer named
explicitly is marked.
"""
import copy


def cmd_restart_when_safe(ports, team, rt, a):
    targets, skipped = _resolve(team, a.targets)
    for s in skipped:
        rt.log(f"restart-when-safe all: {s.display} skipped (a designer)")
    st = team.load_state()
    base = copy.deepcopy(st)
    for s in targets:
        rec = st.setdefault(s.key, {})
        rec["restart_pending"] = True
        if rec.get("restart_marked_at") is None:
            rec["restart_marked_at"] = ports.clock.now()
        ports.out(f"{s.display}: restart pending; the loop ends it once it is idle with no queued mail and no "
                  f"background work, or at its first turn end an hour after the mark, and it starts fresh on its "
                  f"next message")
    team.save_state(st, base)


def _resolve(team, names):
    """Every target session, once each, and the designers `all` skipped, except any also
    named. Exits naming the first unknown target, before anything is logged or saved."""
    designers = {n for n, x in team.data.assistants.items() if str(x.get("role", "")).lower() == "designer"}
    out, skipped = {}, []
    for name in names:
        if name != "all":
            s = team.managed(name)
            if not s:
                raise SystemExit(f"unknown session {name}")
            out[s.key] = s
            continue
        for s in team.sessions():
            if s.key in designers:
                skipped.append(s)
            else:
                out.setdefault(s.key, s)
    return list(out.values()), [s for s in skipped if s.key not in out]
