host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def cmd_status(args):
    with host.registry(args) as reg:
        for name, e in sorted(reg["sessions"].items()):
            idle = (host.now() - host.last_activity(e)) / host.HOUR if e.get("mail") else 0
            extra = " pending-exit" if e.get("pending_exit") else ""
            print(f"{name:24} {e.get('state', '?'):7} pid={e.get('pid')} idle={idle:.1f}h "
                  f"compact_fail={e.get('compact_fail', 0)}{extra}")
    return 0
