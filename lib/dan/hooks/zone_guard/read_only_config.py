"""The git config keys SPEC-branch-flow-v5.5 §8 refuses on a covered role's read: those that run a program or name a
file."""
import re

_KEYS = frozenset({
    "core.fsmonitor", "core.sshcommand", "core.hookspath", "diff.external", "gpg.program", "credential.helper",
    "include.path",
})
_PATTERNS = re.compile(r"alias\..*|includeif\..*|diff\..+\.(?:command|textconv)|filter\..+\.(?:clean|smudge|process)"
                       r"|credential\..+\.helper|gpg\..+\.program", re.S)
_PAGERS = re.compile(r"core\.pager|pager\..+", re.S)
_PLAIN_PAGERS = frozenset({"cat", "less", ""})


def read_only_config(key: str, value: str | None) -> bool:
    """True when setting `key` to `value` (None: a value the line does not show) could run a program or name a
    file."""
    key = key.lower()
    if key in _KEYS or _PATTERNS.fullmatch(key):
        return True
    return bool(_PAGERS.fullmatch(key)) and value not in _PLAIN_PAGERS
