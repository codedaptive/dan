"""require_version: jj's version, refusing one too old or unreadable, for codeteam_jj.require_version."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def require_version(cwd, *, config, run=None) -> tuple[int, int, int]:
    """Return jj's version, refusing one below MIN_VERSION or one that cannot be read."""
    output = host._jj(["--version"], cwd, config, run).stdout.strip()
    match = host._VERSION.match(output)
    if not match:
        raise host.JjError(f"cannot read jj version from {output!r}; need 0.47.1 or later")
    version = tuple(int(part) for part in match.groups())
    if version < host.MIN_VERSION:
        raise host.JjError(f"jj {'.'.join(map(str, version))} found; need 0.47.1 or later")
    return version
