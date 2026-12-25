from dan.hooks.zone_guard.parallel_no_value import PARALLEL_NO_VALUE
from dan.hooks.zone_guard.runner_flag_letters import RUNNER_FLAG_LETTERS

_CONTAINER = frozenset(("--interactive", "--tty", "--detach", "--privileged", "--rm", "--init", "--stdin", "--quiet"))
_LONG_FLAGS = {
    "docker": _CONTAINER | {"--publish-all", "--read-only"},
    "podman": _CONTAINER | {"--latest"},
    "kubectl": _CONTAINER,
    "parallel": PARALLEL_NO_VALUE,
}


def takes_no_value(cmd: str, option: str) -> bool:
    """Whether the word after `option` is not its value: `--`, and for docker, podman, kubectl and parallel one of
    that command's own flags, `--name=value`, or a short cluster whose value is attached (`-uroot`, `-ituroot`). An
    option not known here takes the next word, which keeps more words judged as programs."""
    if option == "--":
        return True
    letters = RUNNER_FLAG_LETTERS.get(cmd)
    if letters is None:
        return False
    if option.startswith("--"):
        return "=" in option or option in _LONG_FLAGS[cmd]
    return len(option) > 1 and len(option[1:].lstrip(letters)) != 1
