from dan.hooks.zone_guard.runner_flag_letters import RUNNER_FLAG_LETTERS

_CONTAINER = frozenset(("--interactive", "--tty", "--detach", "--privileged", "--rm", "--init", "--stdin", "--quiet"))
_LONG_FLAGS = {
    "docker": _CONTAINER | {"--read-only"},
    "podman": _CONTAINER | {"--latest"},
    "kubectl": _CONTAINER,
    "parallel": frozenset("""
        --bar --bg --cat --cleanup --compress --ctag --dry-run --dryrun --eta --exit --fg --fifo --files --group
        --interactive --keep-order --lb --line-buffer --linebuffer --link --no-notice --no-run-if-empty --nonall
        --null --onall --pipe --pipe-part --pipepart --plain --plus --progress --quote --regexp --resume
        --resume-failed --retry-failed --round-robin --semaphore --shuf --silent --tag --tee --tmux --transfer --tty
        --ungroup --verbose --will-cite --xapply --xargs
    """.split()),
}


def takes_no_value(cmd: str, option: str) -> bool:
    """Whether the word after `option` is not its value: `--`, and for docker, podman, kubectl and parallel one of
    that command's own flags or `--name=value`. An option not known here takes the next word, which keeps more words
    judged as programs."""
    if option == "--":
        return True
    letters = RUNNER_FLAG_LETTERS.get(cmd)
    if letters is None:
        return False
    if option.startswith("--"):
        return "=" in option or option in _LONG_FLAGS[cmd]
    return len(option) > 1 and set(option[1:]) <= set(letters)
