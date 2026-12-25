import os
from collections.abc import Iterable, Iterator, Mapping

from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.zone_guard.filled import FILLED
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.runners import RUNNERS
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.takes_no_value import takes_no_value
from dan.hooks.zone_guard.unknown_option import unknown_option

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
    end = next((k for k, c in enumerate(letters) if c not in RUNNERS[cmd].flag_letters + "l"), len(letters))
    return "l" in letters[:end], end == len(letters) - 1


def _advance(cmd: str, word: str, leading: int, is_value: bool, subcommand: str | None
             ) -> tuple[int, bool, str | None]:
    """After `word`: how many words still come before the program, whether the next word is an option's value, and
    the subcommand once read. Podman exec or run's --latest, and exec's -l alone or in a cluster (_option), stand in
    for the container word."""
    if word.startswith("-"):
        latest, valued = _option(cmd, word, subcommand)
        return 0 if latest and leading == 1 and _runs(subcommand) and not is_value else leading, valued, subcommand
    if is_value:
        return leading, False, subcommand
    if leading == RUNNERS[cmd].leading:
        if word in _GROUPS.get(cmd, ()):
            return leading, False, subcommand
        subcommand = word
    return leading - 1, False, subcommand


def _slot(cmd: str, word: str, leading: int, is_value: bool, subcommand: str | None) -> tuple[bool, bool, bool]:
    """Whether `word` is in the program slot, whether the runner starts it there, and whether it is an option after
    which the program slot is unknown (unknown_option)."""
    option = word.startswith("-")
    slot = RUNNERS[cmd].program_slot and leading == 0 and not is_value and not option
    unknown = option and leading >= 0 and not is_value and _runs(subcommand) and unknown_option(cmd, word)
    return slot, slot and _runs(subcommand), unknown


def _no_program(cmd: str, word: str, leading: int, is_value: bool, subcommand: str | None,
                quoted: Mapping[str, bool]) -> bool:
    """Whether `word` is one docker, podman or kubectl reads itself, so it is no program and moves no program slot:
    the subcommand exec or run (not the shell's exec, which would run the words after it), or a quoted container word
    or option value of either, one word whatever it expands to."""
    if leading == RUNNERS[cmd].leading > 0 and not is_value and word in ("exec", "run"):
        return True
    if not quoted.get(word) or word.startswith("-") or not _runs(subcommand):
        return False
    return 0 < leading < RUNNERS[cmd].leading or (is_value and leading >= 0 and RUNNERS[cmd].leading > 0)


def runner_positions(cmd: str, arguments: Iterable[tuple[str, list[str]]], quoted: Mapping[str, bool], *,
                     rewritten: bool = False) -> Iterator[tuple[str, list[str], bool, bool]]:
    """For each of `arguments`: the word, the words after it, whether it may be a program, and whether it is a shell
    reading stdin when the shell rewrites it and no word follows (ssh's words, and the program slot of parallel and
    of docker, podman and kubectl exec and run). Nothing after a NOT_RUNNERS program that docker, podman or kubectl
    exec or run starts: its words are data. When the shell rewrites a word before that program, which may move the
    program slot, each word after it may be a program instead; `rewritten` says an outer runner had such a word.
    Podman exec or run with --latest, or exec with -l, takes no container word, so the next word is the program.
    After an option unknown_option names, before that program, every later word may be the program. The
    words _no_program names are left out; `quoted` (quoted_words) says which words quotes keep whole, and parallel
    joins its words into a line its shell splits again, so the runner it starts has none."""
    if cmd not in RUNNERS:
        yield from ((word, after, True, cmd == "ssh") for word, after in arguments)
        return
    leading = RUNNERS[cmd].leading
    is_value, subcommand = False, None
    rest = iter(arguments)
    for word, after in rest:
        if word in RUNNER_INPUT_MARKERS:
            leading = -1
        if _no_program(cmd, word, leading, is_value, subcommand, quoted):
            leading, is_value, subcommand = _advance(cmd, word, leading, is_value, subcommand)
            continue
        slot, starts, unknown = _slot(cmd, word, leading, is_value, subcommand)
        yield word, after, leading >= 0, starts
        program = os.path.basename(word)
        data = starts and cmd != "parallel" and program in NOT_RUNNERS
        if data and not rewritten:
            return
        if data or unknown or (leading >= 0 and FILLED.search(word)) or (slot and program in _SHELLS):
            yield from ((later, others, True, unknown) for later, others in rest)
            return
        if slot and program in RUNNERS and RUNNERS[program].program_slot:
            yield from runner_positions(program, rest, {} if cmd == "parallel" else quoted, rewritten=rewritten)
            return
        rewritten = rewritten or shell_rewrites(word)
        leading, is_value, subcommand = _advance(cmd, word, leading, is_value, subcommand)
