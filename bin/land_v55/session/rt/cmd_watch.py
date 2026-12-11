host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def cmd_watch(args):
    """Background watcher: exits when an inbox message has no reply, or at the timeout."""
    mail = host.Path(args.inbox).resolve().parent
    end = host.now() + args.timeout
    while True:
        waiting = host.unanswered(mail)
        if waiting:
            print("messages: " + ", ".join(waiting))
            return 0
        if host.now() >= end:
            print("timeout: no messages")
            return 0
        host.time.sleep(min(args.interval, max(0.0, end - host.now())))
