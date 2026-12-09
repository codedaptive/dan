"""ccwuji_require_version: ccwuji's version, refusing one too old or unreadable, for
codeteam_jj.ccwuji_require_version."""

import re

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def ccwuji_require_version(cwd, *, config=None, run=None, wait=True) -> tuple[int, int, int]:
    """Return ccwuji's version from `ccwuji --version --json`, refusing one below CCWUJI_MIN_VERSION or one that cannot
    be read. wait goes to that call: True waits out a held Wuji lock, False raises after one call (codeteam_ccwuji)."""
    answer = host.codeteam_ccwuji(["--version"], cwd, config=config, actor=None, run=run, wait=wait)
    match = _VERSION.match(str(answer.get("version", "")))
    need = ".".join(map(str, host.CCWUJI_MIN_VERSION))
    if not match:
        raise host.JjError(f"cannot read ccwuji version from {answer!r}; need {need} or later")
    version = tuple(int(part) for part in match.groups())
    if version < host.CCWUJI_MIN_VERSION:
        raise host.JjError(f"ccwuji {'.'.join(map(str, version))} found; need {need} or later")
    return version
