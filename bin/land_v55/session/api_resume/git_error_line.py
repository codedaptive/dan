from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def git_error_line(result: subprocess.CompletedProcess) -> str:
    """The line of a failed git command's output that says why: its first fatal: line or rejected ref, else its first
    line, else its exit code (git ends with advice such as "and the repository exists.", which says nothing)."""
    lines = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
    why = [line for line in lines if line.startswith("fatal:") or "rejected]" in line]
    return (why or lines or [f"exit {result.returncode}"])[0]
