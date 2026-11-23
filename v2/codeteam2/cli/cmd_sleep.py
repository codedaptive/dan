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
            if not a.force and (st.get(s.key, {}).get("bg_until") or 0) > time.time():
                print(f"{s.display}: left running: background work is running in it; --force ends it with its work")
            else:
                print(f"{s.display}: not ended (unsent text in its input box, its pane shows a subagent's view, or herdr refused); try again")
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
