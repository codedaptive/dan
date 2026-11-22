host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def alive(pid):
    if not pid:
        return False
    share = host._SESSION.parents[2] / "share"
    if str(share) not in host.sys.path:
        host.sys.path.insert(0, str(share))
    from codeteam_pid_alive import pid_alive
    if not pid_alive(pid):
        return False
    # A zombie still answers kill(0), and pid_alive counts it live even under another user; treat it as gone.
    r = host.subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return r.returncode == 0 and not r.stdout.strip().startswith("Z")
