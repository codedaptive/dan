host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def git(swt, *a, check=True):
    return host.subprocess.run(["git", "-C", swt, *a], capture_output=True, text=True, check=check)
