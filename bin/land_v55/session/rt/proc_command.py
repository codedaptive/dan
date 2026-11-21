host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def proc_command(pid):
    r = host.subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""
