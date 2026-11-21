from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _lane_process(t, n) -> bool:
    """A claude process launched for session n. Every launch, v1's or v2's, passes the session's role
    file to claude, so a process holding it is that session. The launch script alone is not enough: it
    execs claude, and v2's scripts live in team/v2/launch (2026-10-29: under v2 every running lane read
    as asleep here and its scratchpad was emptied each hour)."""
    script = t.home / "launch" / f"{n}.sh"
    role = t.home / "roles" / f"{n}.md"
    return any(host.subprocess.run(["pgrep", "-f", "--", str(x)], capture_output=True).returncode == 0
               for x in (script, f"--append-system-prompt-file {role}"))
