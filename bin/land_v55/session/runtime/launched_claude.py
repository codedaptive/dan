from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launched_claude(t, n):
    """PID of the claude child of session n's launch script, or None."""
    rt = host._rt()
    script = str(t.home / "launch" / f"{n}.sh")
    for parent in host.subprocess.run(["pgrep", "-f", script], capture_output=True, text=True).stdout.split():
        for pid in host.subprocess.run(["pgrep", "-P", parent], capture_output=True, text=True).stdout.split():
            if "claude" in rt.proc_command(int(pid)):
                return int(pid)
    return None
