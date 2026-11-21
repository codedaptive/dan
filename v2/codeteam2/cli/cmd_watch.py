import sys
import time

from ..store import RUNTIME


def cmd_watch(team, rt, a):
    """v1's watch, for role files that still use it. Messages reach a session only as [codeteam]
    prompts from the loop: a request read in a tool's output is (rightly) treated by the model as
    untrusted, so watch never shows message text (found in the smoke run, 2026-10-24). With --now
    it says what is waiting; without it, it waits until something is, then says so."""
    s = team.session(a.name)
    if not s:
        sys.exit(f"unknown session {a.name}")
    deadline = time.time() + (float(a.timeout) if a.timeout else 3600)
    while True:
        rows = [m for m in rt.store.pending(s.key, held=True) if m["kind"] != RUNTIME]
        if rows or a.now or time.time() > deadline:
            break
        time.sleep(2)
    if rows:
        print(f"{len(rows)} message(s) waiting for {s.display}: " +
              ", ".join(f"#{m['id']} {m['kind']} from {m['sender']}" for m in rows) +
              ". codeteam v2 delivers each to you as a prompt beginning with [codeteam] as soon as your turn "
              "ends: end your turn to receive it.")
    else:
        print(f"nothing waiting for {s.display}. Messages arrive as prompts beginning with [codeteam]; "
              "no watcher is needed.")
