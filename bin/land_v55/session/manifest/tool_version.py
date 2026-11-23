from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tool_version(name: str) -> str:
    """'<first line of `name --version`> (<path>)' for the tool, looked up first on this process's PATH (the PATH the
    gate runs under), then in ~/.local/bin; 'missing (not on PATH nor in <~/.local/bin>)' when neither has it,
    'unknown (<path>)' when it will not report a version.
    Never raises: push-up calls it after the branch has already moved on exchange."""
    local_bin = host.Path.home() / ".local" / "bin"
    path = host.shutil.which(name) or host.shutil.which(name, path=str(local_bin))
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
