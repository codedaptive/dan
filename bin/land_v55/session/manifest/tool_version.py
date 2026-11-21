from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tool_version(name: str) -> str:
    """'<first line of `name --version`> (<path>)' for the tool as resolved under this process's PATH (the PATH
    the gate runs under); 'missing' when it is not on PATH, 'unknown (<path>)' when it will not report a version.
    Never raises: push-up calls it after the branch has already moved on exchange."""
    path = host.shutil.which(name)
    if path is None:
        return "missing"
    try:
        r = host.subprocess.run([path, "--version"], capture_output=True, text=True, errors="replace",
                           timeout=10)
    except (OSError, host.subprocess.SubprocessError):
        return f"unknown ({path})"
    lines = (r.stdout.strip() or r.stderr.strip()).splitlines()
    if r.returncode != 0 or not lines:
        return f"unknown ({path})"
    return f"{lines[0].strip()} ({path})"
