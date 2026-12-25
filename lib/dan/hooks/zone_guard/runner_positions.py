import os
from collections.abc import Iterable, Iterator

from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.zone_guard.filled import FILLED
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.program_slot_runners import PROGRAM_SLOT_RUNNERS
from dan.hooks.zone_guard.runner_flag_letters import RUNNER_FLAG_LETTERS
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.takes_no_value import takes_no_value
from dan.hooks.zone_guard.target_first_runners import TARGET_FIRST_RUNNERS

_GROUPS = {"docker": ("container", "compose"), "podman": ("container", "compose")}
_SHELLS = frozenset((*SHELL_LINES, "ssh", "busybox"))


def _runs(subcommand: str | None) -> bool:
    """Whether `subcommand` may start a program; None, before it is read, may."""
    return subcommand is None or subcommand in ("exec", "run") or shell_rewrites(subcommand)


def _option(cmd: str, word: str, subcommand: str | None) -> tuple[bool, bool]:
    """Whether the option `word` holds podman's --latest, and whether the next word is its value. Podman exec's short
    options are read letter by letter: `l` is --latest, and the first letter that takes a value ends the cluster, its
    value the rest of the word or, with none left, the next word."""
    if cmd != "podman" or subcommand != "exec" or word == "-" or word.startswith("--"):
        latest = cmd == "podman" and word == "--latest"
        return latest, not (latest or takes_no_value(cmd, word))
    letters = word[1:]
    end = next((k for k, c in enumerate(letters) if c not in RUNNER_FLAG_LETTERS[cmd] + "l"), len(letters))
    return "l" in letters[:end], end == len(letters) - 1


def _advance(cmd: str, word: str, leading: int, is_value: bool, subcommand: str | None
             ) -> tuple[int, bool, str | None]:
    """After `word`: how many words still come before the program, whether the next word is an option's value, and
    the subcommand once read. Podman exec or run's --latest, and exec's -l alone or in a cluster (_option), stand in
    for the container word."""
    if word.startswith("-"):
        latest, valued = _option(cmd, word, subcommand)
        no_container = latest and leading == 1 and _runs(subcommand) and not is_value
        return 0 if no_container else leading, valued, subcommand
    if is_value:
        return leading, False, subcommand
    if leading == TARGET_FIRST_RUNNERS[cmd]:
        if word in _GROUPS.get(cmd, ()):
            return leading, False, subcommand
        subcommand = word
    return leading - 1, False, subcommand


def runner_positions(cmd: str, arguments: Iterable[tuple[str, list[str]]], *, rewritten: bool = False
                     ) -> Iterator[tuple[str, list[str], bool, bool]]:
    """For each of `arguments`: the word, the words after it, whether it may be a program, and whether it is a shell
    reading stdin when the shell rewrites it and no word follows (ssh's words, and the program slot of parallel and
    of docker, podman and kubectl exec and run). Nothing after a NOT_RUNNERS program that docker, podman or kubectl
    exec or run starts: its words are data. When the shell rewrites a word before that program, which may move the
    program slot, each word after it may be a program instead; `rewritten` says an outer runner had such a word.
    Podman exec or run with --latest, or exec with -l, takes no container word, so the next word is the program."""
    if cmd not in TARGET_FIRST_RUNNERS:
        yield from ((word, after, True, cmd == "ssh") for word, after in arguments)
        return
    leading = TARGET_FIRST_RUNNERS[cmd]
    is_value, subcommand = False, None
    rest = iter(arguments)
    for word, after in rest:
        if word in RUNNER_INPUT_MARKERS:
            leading = -1
        slot = cmd in PROGRAM_SLOT_RUNNERS and leading == 0 and not is_value and not word.startswith("-")
        starts = slot and _runs(subcommand)
        yield word, after, leading >= 0, starts
        program = os.path.basename(word)
        data = starts and cmd != "parallel" and program in NOT_RUNNERS
        if data and not rewritten:
            return
        if data or (leading >= 0 and FILLED.search(word)) or (slot and program in _SHELLS):
            yield from ((later, others, True, False) for later, others in rest)
            return
        if slot and program in PROGRAM_SLOT_RUNNERS:
            yield from runner_positions(program, rest, rewritten=rewritten)
            return
        rewritten = rewritten or shell_rewrites(word)
        leading, is_value, subcommand = _advance(cmd, word, leading, is_value, subcommand)
