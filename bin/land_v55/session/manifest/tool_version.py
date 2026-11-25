from __future__ import annotations

import sys

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tool_version(name: str) -> str:
    """'<first line of `name --version`> (<path>)' for the tool, found by share's find_tool (PATH, then the local bin
    dir); 'missing (not on PATH nor in <find_tool's second place>)' when neither has it (with no home known that
    place reads '~/.local/bin (not searched: no home known)'), 'unknown (<path>)' when it will not report a version.
    Never raises: push-up calls it after the branch has already moved on exchange."""
    share = str(host.TOOL_DIR / "share")
    if share not in sys.path:
        sys.path.insert(0, share)
    from codeteam_find_tool import find_tool

    path, places = find_tool(name)
    if path is None:
        return f"missing (not on {places[0]} nor in {places[1]})"
    try:
        r = host.subprocess.run([path, "--version"], capture_output=True, text=True, errors="replace",
                           timeout=10)
    except (OSError, host.subprocess.SubprocessError):
        return f"unknown ({path})"
    lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
    if r.returncode != 0 or not lines:
        return f"unknown ({path})"
    return f"{lines[0].strip()} ({path})"
