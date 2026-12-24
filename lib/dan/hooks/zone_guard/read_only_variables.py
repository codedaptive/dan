"""The environment SPEC-branch-flow-v5.5 §8 refuses on a covered role's read: variables that run a program or name a
file."""
import re
import shlex

from dan.hooks.zone_guard.read_only_config import read_only_config

_ALWAYS = frozenset({
    "GIT_EXTERNAL_DIFF", "GIT_EXEC_PATH", "GIT_SSH", "GIT_SSH_COMMAND", "GIT_ASKPASS", "GIT_INDEX_FILE", "GIT_CONFIG",
    "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM",
})
_PLAIN_TRACES = frozenset({"1", "2", "true", ""})
_KEY = re.compile(r"GIT_CONFIG_KEY_(\d+)")


def read_only_variables(pairs: list[tuple[str, str]]) -> str | None:
    """The first variable of the (name, value) `pairs`, in order, that could make a git read run a program or write
    a file; None when there is none. A later assignment of a name is judged too."""
    values = dict(pairs)
    return next((name for name, value in pairs if _risky(name, value, values)), None)


def _risky(name: str, value: str, values: dict) -> bool:
    if name in _ALWAYS:
        return True
    if name in ("GIT_PAGER", "PAGER"):
        return read_only_config("core.pager", value)
    if name.startswith("GIT_TRACE"):
        return value.lower() not in _PLAIN_TRACES
    if name == "GIT_CONFIG_PARAMETERS":
        return _parameters(value)
    if key := _KEY.fullmatch(name):
        return read_only_config(value, values.get(f"GIT_CONFIG_VALUE_{key.group(1)}"))
    return False


def _parameters(value: str) -> bool:
    try:
        settings = shlex.split(value)
    except ValueError:
        return True
    return any(read_only_config(*_key_value(setting)) for setting in settings)


def _key_value(setting: str) -> tuple[str, str | None]:
    key, glued, value = setting.partition("=")
    return key, value if glued else ""
