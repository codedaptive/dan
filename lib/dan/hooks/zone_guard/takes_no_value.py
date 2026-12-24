from dan.hooks.zone_guard.runner_flag_letters import RUNNER_FLAG_LETTERS

_LONG_FLAGS = frozenset(("--interactive", "--tty", "--detach", "--privileged", "--rm", "--init", "--stdin", "--quiet"))


def takes_no_value(cmd: str, option: str) -> bool:
    """Whether the word after `option` is not its value: `--`, and for docker, podman and kubectl a known flag or
    `--name=value`. An option not known here takes the next word, which keeps more words judged as programs."""
    if option == "--":
        return True
    letters = RUNNER_FLAG_LETTERS.get(cmd)
    if letters is None:
        return False
    if option.startswith("--"):
        return "=" in option or option in _LONG_FLAGS
    return len(option) > 1 and set(option[1:]) <= set(letters)
