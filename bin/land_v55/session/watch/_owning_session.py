from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _owning_session():
    """The Claude Code process this watch runs under (nearest ancestor), or None."""
    pid = host.os.getppid()
    for _ in range(8):
        r = host.subprocess.run(["ps", "-o", "ppid=,command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if not r:
            return None
        ppid, _, cmd = r.partition(" ")
        if "/.local/bin/claude" in cmd or cmd.strip().endswith("/claude") or " claude " in f" {cmd} ":
            return pid
        if not ppid.strip().isdigit() or int(ppid) <= 1:
            return None
        pid = int(ppid)
    return None
