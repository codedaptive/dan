import sys

from ..scheduler import READY


def cmd_sleep(team, rt, a):
    s = team.session(a.name)
    if not s:
        sys.exit(f"unknown session {a.name}")
    st = team.load_state()
    status = rt.observe(rt.workspace()).get(s.key, ("absent",))[0]
    if status == "absent":
        print(f"{s.display}: not running")
    elif status in READY or a.force:
        if not rt.stop(s, st, "asked" if a.force else "sleep"):
            print(f"{s.display}: not ended (unsent text in its input box, its pane shows a subagent's view, or herdr refused); try again")
        elif a.force:
            print(f"{s.display}: /exit sent; it ends with its background work")
        else:
            print(f"{s.display}: /exit sent; it ends, or is left running if background work is running "
                  f"(--force ends it with its work)")
        team.save_state(st)
    else:
        # Nothing is recorded: the loop ends a lane only by its swap and idle-exit rules (D373, Orc-Tessera #4027).
        print(f"{s.display} is {status}: not ended, and nothing is queued; run sleep again once it is idle, "
              f"or use --force to end it now (its background agents with it)")
