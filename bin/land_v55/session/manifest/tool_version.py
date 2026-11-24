from __future__ import annotations

import os

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tool_version(name: str) -> str:
    """'<first line of `name --version`> (<path>)' for the tool, looked up first on this process's PATH (the PATH the
    gate runs under), then in the local bin dir (~/.local/bin, expanded) when that dir is absolute; 'missing (...)'
    naming PATH and that local bin dir when neither has it, 'unknown (<path>)' when it will not report a version.
    Never raises: push-up calls it after the branch has already moved on exchange. expanduser leaves '~' as it is
    when no home is known, where Path.home() would raise; that relative dir is skipped, since which would resolve it
    against the cwd and could run an executable planted there."""
    local_bin = host.os.path.expanduser("~/.local/bin")
    path = host.shutil.which(name) or (host.shutil.which(name, path=local_bin) if os.path.isabs(local_bin) else None)
    if path is None:
        return f"missing (not on PATH nor in {local_bin})"
    try:
        r = host.subprocess.run([path, "--version"], capture_output=True, text=True, errors="replace",
                           timeout=10)
    except (OSError, host.subprocess.SubprocessError):
        return f"unknown ({path})"
    lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
    if r.returncode != 0 or not lines:
        return f"unknown ({path})"
    return f"{lines[0].strip()} ({path})"
