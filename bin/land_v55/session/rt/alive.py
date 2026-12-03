host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def alive(pid):
    if not pid:
        return False
    share = host._SESSION.parents[2] / "share"
    if str(share) not in host.sys.path:
        host.sys.path.insert(0, str(share))
    from codeteam_pid_alive import pid_alive
    return pid_alive(pid)
