from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_tick(t: Team, args):
    """Cron, hourly. 1 h idle: /exit; if it stays, ask; then a precise kill of the
    one recorded PID. 3 h idle: /compact, reached only when CT_EXIT_HOURS is set above CT_COMPACT_HOURS. /exit, its
    Enter and /compact go only to the pane type_checked finds owned by the recorded pid with its recorded start time;
    a session recorded before identities were still gets /compact. Asleep sessions are skipped."""
    rt = host._rt()
    lock = host.cron_lock(t)
    team = host.load_team(t)
    reg = host.load_json(host.registry_file(t), {})
    now = host.time.time()
    for n, e in sorted(reg.items()):
        if e.get("state") != "awake" or not t.managed(n):
            continue
        if not rt.alive(e.get("pid")):
            host.put_to_sleep(t, team, n, e, "process ended")
            continue
        idle_h = (now - host.last_activity(t, n, e)) / 3600
        if e.get("pending_exit"):
            answer = host.idle_reply(t, team, n, e["pending_exit"])
            if answer == "busy":
                e.update(pending_exit=None, activity_floor=now)
                host.say_line(f"{n}: busy; idle reset")
            elif rt.precise_kill(n, e):
                host.put_to_sleep(t, team, n, e, f"kill after idle check ({answer or 'no answer'})")
            continue
        if idle_h >= host.EXIT_AFTER_H:
            if not host.type_checked(t, team, n, e, "/exit", stop=True):
                continue
            host.say_line(f"{n}: idle {idle_h:.1f} h, /exit")
            if not rt.wait_gone(e["pid"], 3):
                # Running background shells (the watcher) open an exit menu;
                # its first choice, "Exit and stop tasks", is selected.
                host.type_checked(t, team, n, e, "", stop=True)
            if rt.wait_gone(e["pid"], 15):
                host.put_to_sleep(t, team, n, e, "/exit")
            else:
                host.post(t, host.session_channel(t, team, n), host.IDLE_SENDER, "REQUEST", n,
                     f"Idle check: reply `{t.cmd('say')} {n} {n} ANSWER {host.IDLE_SENDER} idle` "
                     f"or `... busy`.")
                e["pending_exit"] = now
            continue
        if idle_h >= host.COMPACT_AFTER_H:
            tried = e.get("compact_try")
            if tried and tried > host.last_activity(t, n, e):
                count = rt.compact_count(e)
                if count is not None and count > e.get("compact_count_at_try", 0):
                    e["compacted_at"] = tried
                    continue
                if count is None:
                    continue
                e["compact_fail"] = e.get("compact_fail", 0) + 1
            e["compact_count_at_try"] = rt.compact_count(e) or 0
            e["compact_try"] = now
            host.say_line(f"{n}: idle {idle_h:.1f} h, /compact")
            host.type_checked(t, team, n, e, "/compact", stop=False)
    # Merge, not overwrite: keep any entry relaunched while this tick ran.
    with host.registry_txn(t) as fresh:
        for n, e in reg.items():
            if n not in fresh or fresh[n].get("launched_at") == e.get("launched_at"):
                fresh[n] = e
