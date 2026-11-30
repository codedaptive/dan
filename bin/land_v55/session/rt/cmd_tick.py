host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time

__all__ = ('COMPACT_AFTER', 'EXIT_AFTER', 'EXIT_WAIT', 'cmd_tick')

COMPACT_AFTER = float(host.os.environ.get("CT_COMPACT_HOURS", "3")) * host.HOUR
EXIT_AFTER = float(host.os.environ.get("CT_EXIT_HOURS", "1")) * host.HOUR
EXIT_WAIT = float(host.os.environ.get("CT_EXIT_WAIT", "15"))


def cmd_tick(args):
    """Check awake sessions: record compact attempts or request an idle reply before a precise kill.

    The default exit threshold is 1 hour; compaction at 3 hours is reached only when
    CT_EXIT_HOURS is set above CT_COMPACT_HOURS, since exit is checked first. type_line
    is a no-op. Clean a session's worktree when it is put to sleep, not on subsequent
    ticks while it is asleep.
    """
    with host.registry(args) as reg:
        for name, e in sorted(reg["sessions"].items()):
            if e.get("state") != "awake":
                continue
            if not host.alive(e.get("pid")):
                host.put_to_sleep(name, e, "process ended")
                continue
            idle = host.now() - host.last_activity(e)
            pend = e.get("pending_exit")
            if pend:
                reply = host.mail_dirs(e["mail"])[1] / pend
                answer = reply.read_text().strip().lower() if reply.exists() else ""
                if answer.startswith("busy"):
                    e.update(pending_exit=None, activity_floor=host.now())
                    host.log(f"{name}: answered busy; idle reset")
                elif host.precise_kill(name, e):
                    host.put_to_sleep(name, e, f"kill after idle check ({answer or 'no answer'})")
                continue
            if idle >= host.EXIT_AFTER:
                host.log(f"{name}: idle {idle / host.HOUR:.2f} h, typing /exit")
                try:
                    host.type_line(e["target"], "/exit")
                except Exception as ex:  # noqa: BLE001
                    host.log(f"{name}: typing failed: {ex}")
                if host.wait_gone(e["pid"], host.EXIT_WAIT):
                    host.put_to_sleep(name, e, "/exit")
                else:
                    fname = f"{host.IDLE_CHECK}{int(host.now())}.md"
                    inbox = host.mail_dirs(e["mail"])[0]
                    inbox.mkdir(parents=True, exist_ok=True)
                    (inbox / fname).write_text("Are you idle? Reply `idle` or `busy` in one word.\n")
                    e["pending_exit"] = fname
                    host.log(f"{name}: /exit did not end it; sent {fname}")
                continue
            if idle >= host.COMPACT_AFTER:
                tried = e.get("compact_try")
                if tried and tried > host.last_activity(e):
                    count = host.compact_count(e)
                    if count is not None and count > e.get("compact_count_at_try", 0):
                        if not e.get("compacted_at") or e["compacted_at"] < tried:
                            e["compacted_at"] = tried
                            host.log(f"{name}: compaction confirmed")
                        continue
                    if count is None:
                        continue  # no transcript to check; one attempt per idle stretch
                    e["compact_fail"] = e.get("compact_fail", 0) + 1
                    host.log(f"{name}: compaction not seen; retrying")
                host.log(f"{name}: idle {idle / host.HOUR:.2f} h, typing /compact")
                e["compact_count_at_try"] = host.compact_count(e) or 0
                e["compact_try"] = host.now()
                try:
                    host.type_line(e["target"], "/compact")
                except Exception as ex:  # noqa: BLE001
                    host.log(f"{name}: typing failed: {ex}")
    return 0
