import os
from collections.abc import Iterable, Iterator

from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.zone_guard.filled_template import FILLED
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.program_slot_runners import PROGRAM_SLOT_RUNNERS
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.takes_no_value import takes_no_value
from dan.hooks.zone_guard.target_first_runners import TARGET_FIRST_RUNNERS

_GROUPS = {"docker": ("container", "compose"), "podman": ("container", "compose")}
_SHELLS = frozenset((*SHELL_LINES, "ssh", "busybox"))


def runner_positions(cmd: str, arguments: Iterable[tuple[str, list[str]]]
                     ) -> Iterator[tuple[str, list[str], bool, bool]]:
    """For each of `arguments`: the word, the words after it, whether it may be a program, and whether it is a shell
    reading stdin when the shell rewrites it and no word follows (ssh's words, and the program slot of parallel and
    of docker, podman and kubectl exec and run). Nothing after a NOT_RUNNERS program that docker, podman or kubectl
    exec or run starts: its words are data."""
    if cmd not in TARGET_FIRST_RUNNERS:
        yield from ((word, after, True, cmd == "ssh") for word, after in arguments)
        return
    first = leading = TARGET_FIRST_RUNNERS[cmd]
    is_value, runs = False, True
    rest = iter(arguments)
    for word, after in rest:
        if word in RUNNER_INPUT_MARKERS:
            leading = -1
        slot = cmd in PROGRAM_SLOT_RUNNERS and leading == 0 and not is_value and not word.startswith("-")
        yield word, after, leading >= 0, slot and runs
        program = os.path.basename(word)
        if slot and runs and cmd != "parallel" and program in NOT_RUNNERS:
            return
        if (leading >= 0 and FILLED.search(word)) or (slot and program in _SHELLS):
            yield from ((later, others, True, False) for later, others in rest)
            return
        if slot and program in PROGRAM_SLOT_RUNNERS:
            yield from runner_positions(program, rest)
            return
        if word.startswith("-"):
            is_value = not takes_no_value(cmd, word)
        elif is_value:
            is_value = False
        elif leading != first or word not in _GROUPS.get(cmd, ()):
            runs = runs and (leading != first or word in ("exec", "run") or shell_rewrites(word))
            leading -= 1
