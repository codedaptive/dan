"""Mark sessions for a fresh restart when idle or at the first turn end at least an hour after marking, even if busy."""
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
        ports.out(f"{s.display}: restart pending; the loop ends it once it is idle with no background work, "
                  "or at its first turn end at least an hour after the mark, even if busy; "
                  "queued mail does not delay the restart and is delivered afterward; "
                  "it starts fresh on its next message")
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
