"""codeteam2 restart-when-safe: mark sessions to be restarted fresh once that is safe.

The command only records `restart_pending` in the team's state; it types nothing and sends no mail. Ending a
session now could cut off its work in hand, its unread mail or its background agents, so the loop does the
restart: it ends a marked session once it is idle with no queued mail and no background work, and the session
starts fresh on its next message. `all` marks every session except the designers, which the user talks to;
a designer named explicitly is marked.
"""
import copy


def cmd_restart_when_safe(ports, team, rt, a):
    targets, skipped = _resolve(team, a.targets)
    for s in skipped:
        rt.log(f"restart-when-safe all: {s.display} skipped (a designer)")
    st = team.load_state()
    base = copy.deepcopy(st)
    for s in targets:
        st.setdefault(s.key, {})["restart_pending"] = True
        # A mark is printed, not logged: the logger prints a timestamped line too, so a repeated run would not
        # print what the first did. The loop logs the restart itself when it ends the session.
        ports.out(f"{s.display}: restart pending; the loop ends it once it is idle with no queued mail and no "
              f"background work, and it starts fresh on its next message")
    team.save_state(st, base)


def _resolve(team, names):
    """Every target session, once each, and the designers `all` skipped, except any also
    named. Exits naming the first unknown target, before anything is logged or saved."""
    designers = {n for n, x in team.data.assistants.items() if str(x.get("role", "")).lower() == "designer"}
    out, skipped = {}, []
    for name in names:
        if name != "all":
            s = team.session(name)
            if not s:
                raise SystemExit(f"unknown session {name}")
            out[s.key] = s
            continue
        for s in team.sessions():
            if s.key in designers:
                skipped.append(s)
            else:
                out.setdefault(s.key, s)
    # A designer named explicitly as well as through `all` is marked, so it is not reported as skipped.
    return list(out.values()), [s for s in skipped if s.key not in out]
