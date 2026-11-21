import sys

from ..store import RUNTIME


def cmd_compact_now(team, rt, a):
    s = team.session(a.name)
    if not s:
        sys.exit(f"unknown session {a.name}")
    rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key,
                 "/compact Keep the Refocus report and the handoff above verbatim as the working state. "
                 "Summarize everything before them in a few lines.")
    rt.store.add("runtime", "codeteam", RUNTIME, s.display, s.key,
                 "Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md (find your handoff, walk "
                 "back if needed, check the repo), then carry on with the work in progress.")
    print(f"{s.display}: /compact and the resume line queued; the loop sends them when it is idle")
