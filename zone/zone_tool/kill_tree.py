"""Signal a process and every descendant."""
import os
import subprocess


def kill_tree(pid, sig):
    """Signal pid and every descendant, children first found by pgrep -P."""
    kids = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    for k in kids:
        kill_tree(int(k), sig)
    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        pass
