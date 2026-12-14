from dan.model.mail import RUNTIME
from dan.scheduler.refresh_in_progress import refresh_in_progress


def cmd_compact_now(ports, team, rt, a):
    """Queue /compact and a resume line for session a.name, which the loop types when it is idle; while a refresh
    of the loop's is in progress for it (refresh_in_progress), queue nothing. Logs one line either way through rt.log
    (the loop's log; the stop hook discards stdout)."""
    s = team.session(a.name)
    if not s:
        raise SystemExit(f"unknown session {a.name}")
    if refresh_in_progress(rt, team.load_state().get(s.key, {})):
        rt.log(f"{s.display}: the loop's refresh is in progress; /compact not queued")
        return
    rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key,
                 "/compact Keep the Refocus report and the handoff above verbatim as the working state. "
                 "Summarize everything before them in a few lines.")
    rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key,
                 "Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md (find your handoff, walk "
                 "back if needed, check the repo), then carry on with the work in progress.")
    rt.log(f"{s.display}: /compact and the resume line queued; the loop sends them when it is idle")
