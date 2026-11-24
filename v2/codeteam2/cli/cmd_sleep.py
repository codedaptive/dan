import copy
import sys
import time

from ..scheduler import READY

# A fresh restart may be starting a lead; an /exit then raises Claude Code's background-work dialog.
RESTART_GRACE_S = 300


def cmd_sleep(team, rt, a):
    s = team.session(a.name)
    if not s:
        sys.exit(f"unknown session {a.name}")
    st = team.load_state()
    base = copy.deepcopy(st)
    status = rt.observe(rt.workspace()).get(s.key, ("absent",))[0]
    restarted_ago = time.time() - (st.get(s.key, {}).get("starting_at") or 0)
    if status == "absent":
        print(f"{s.display}: not running")
    elif restarted_ago < RESTART_GRACE_S:
        print(f"{s.display}: the loop restarted it {int(restarted_ago)} s ago, so it is not ended now; "
              f"run sleep again after {RESTART_GRACE_S // 60} minutes")
    elif status in READY or a.force:
        if not rt.stop(s, st, "asked" if a.force else "sleep"):
            print(_left_running_line(s, st, base, a.force))
        elif a.force:
            print(f"{s.display}: /exit sent; it ends with its background work")
        else:
            print(f"{s.display}: /exit sent; it ends, or is left running if background work is running "
                  f"(--force ends it with its work)")
        team.save_state(st, base)
    else:
        # Nothing is recorded: the loop ends a lane only by its swap and idle-exit rules (D373, Orc-Tessera #4027).
        print(f"{s.display} is {status}: not ended, and nothing is queued; run sleep again once it is idle, "
              f"or use --force to end it now (its background agents with it)")


def _left_running_line(s, st, base, force):
    """Why rt.stop left the session running. A forced stop that set or moved the hold (bg_until later than in
    base) met an exit dialog its stop had already answered, so confirm_exit answered Stay; that cause is named
    instead of the generic one. A forced stop's own answer is Exit and stop tasks and sets no hold. Every other
    cause, an exit question gone before it was answered among them (rt.stop puts the record back), gets the
    generic line."""
    bg_until = st.get(s.key, {}).get("bg_until") or 0
    held = bg_until > (base.get(s.key, {}).get("bg_until") or 0)
    if force and held:
        return (f"{s.display}: left running: background work is running in it and its exit question was answered "
                f"Stay; run sleep --force again to end it with its work")
    if not force and (held or bg_until > time.time()):
        return f"{s.display}: left running: background work is running in it; --force ends it with its work"
    return (f"{s.display}: not ended (unsent text in its input box, its pane shows a subagent's view, "
            f"herdr refused, or its exit question went before it was answered); try again")
