host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def alive(pid):
    if not pid:
        return False
    try:
        host.os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # A zombie still answers kill(0); treat it as gone.
    r = host.subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return r.returncode == 0 and not r.stdout.strip().startswith("Z")
