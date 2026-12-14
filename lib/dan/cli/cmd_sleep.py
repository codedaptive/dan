import copy

from dan.model.scheduler import READY

# A fresh restart may be starting a lead; an /exit then raises Claude Code's background-work dialog.
RESTART_GRACE_S = 300


def cmd_sleep(ports, team, rt, a):
    s = team.session(a.name)
    if not s:
        raise SystemExit(f"unknown session {a.name}")
    st = team.load_state()
    base = copy.deepcopy(st)
    status = rt.observe(rt.workspace()).get(s.key, ("absent",))[0]
    restarted_ago = ports.clock.now() - (st.get(s.key, {}).get("starting_at") or 0)
    if status == "absent":
        ports.out(f"{s.display}: not running")
    elif restarted_ago < RESTART_GRACE_S:
        ports.out(f"{s.display}: the loop restarted it {int(restarted_ago)} s ago, so it is not ended now; "
              f"run sleep again after {RESTART_GRACE_S // 60} minutes")
    elif status in READY or a.force:
        if not rt.stop(s, st, "asked" if a.force else "sleep"):
            ports.out(_left_running_line(ports, s, st, base, a.force))
        elif a.force:
            ports.out(f"{s.display}: /exit sent; it ends with its background work")
        else:
            ports.out(f"{s.display}: /exit sent; it ends, or is left running if background work is running "
                  f"(--force ends it with its work)")
        team.save_state(st, base)
    else:
        # Nothing is recorded: the loop ends a lane only by its swap and idle-exit rules (Orc-Tessera #4027).
        ports.out(f"{s.display} is {status}: not ended, and nothing is queued; run sleep again once it is idle, "
              f"or use --force to end it now (its background agents with it)")


def _left_running_line(ports, s, st, base, force):
    """Why rt.stop left the session running. An unforced stop held for its background work (bg_until set or
    moved by this stop, or a hold still running) is named as that. A forced stop's own answer is Exit and stop
    tasks and sets no hold. Every other cause, an exit question gone before it was answered among them (rt.stop
    puts the record back), gets the generic line."""
    bg_until = st.get(s.key, {}).get("bg_until") or 0
    held = bg_until > (base.get(s.key, {}).get("bg_until") or 0)
    if not force and (held or bg_until > ports.clock.now()):
        return f"{s.display}: left running: background work is running in it; --force ends it with its work"
    return (f"{s.display}: not ended (unsent text in its input box, a permission prompt, its pane shows a "
            f"subagent's view, an unknown owner in its pane, herdr refused, or its exit question went before it "
            f"was answered); try again")
