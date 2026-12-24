"""SPEC-branch-flow-v5.5 §8 "The roles that never edit run git read-only": the reads they keep, the rest refused."""
import os
from itertools import takewhile

from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.could_be_git import could_be_git
from dan.hooks.zone_guard.git_commands import GIT_COMMANDS
from dan.hooks.zone_guard.line_assignments import line_assignments
from dan.hooks.zone_guard.read_only_config import read_only_config
from dan.hooks.zone_guard.read_only_refusal import read_only_refusal
from dan.hooks.zone_guard.read_only_variables import read_only_variables

_READS = frozenset({
    "status", "log", "diff", "show", "blame", "rev-parse", "ls-files", "ls-tree", "cat-file", "describe",
    "rev-list", "shortlog", "grep", "merge-base", "show-ref", "for-each-ref",
})
_GREP_VALUE_LETTERS = "efABCm"


def read_only_agent_refusal(ctx, program: str, args: list[str], envs: dict, *, guessed: bool = False) -> str | None:
    """Why this session's role may not run the program word `program` (git, or a dashed git-<verb>, by basename) with
    `args` under the VAR=value prefix `envs`; None when it may, or when it is not git. A `guessed` program is a word
    the shell rewrites: it is judged only when it could expand to git and its verb is a git command name."""
    name = os.path.basename(program)
    guessed = guessed and name != "git"
    dashed = could_be_git(program) if guessed else ""
    if dashed is None:
        return None
    if dashed:
        args, guessed = [dashed, *args], False
    elif name.startswith("git-") and not guessed:
        args = [name.removeprefix("git-"), *args]
    elif name != "git" and not guessed:
        return None
    at = git_globals(["git", *args], envs)[2] - 1
    if at >= len(args) or (guessed and args[at] not in GIT_COMMANDS):
        return None
    what = _refused(args[:at], args[at], args[at + 1:], envs, ctx.state.TOP_LEVEL_COMMAND or "")
    return None if what is None else read_only_refusal(ctx, what)


def _refused(globals_: list[str], sub: str, rest: list[str], envs: dict, line: str) -> str | None:
    if sub not in _READS:
        return f"`git {sub}` is not a read"
    pairs = [(k, v) for k, v in envs.items() if not k.startswith(" ")] + line_assignments(line)
    option = read_only_variables(pairs) or _global_option(globals_) or _verb_option(sub, rest)
    if option:
        return f"`git {sub}` with `{option}` can write a file or run a program"
    return None


def _global_option(globals_: list[str]) -> str | None:
    words = iter(globals_)
    for word in words:
        name, glued, value = word.partition("=")
        if name == "--exec-path" and glued:
            return name
        if name in ("-c", "--config-env"):
            setting = value if glued else next(words, "")
            key, has_value, given = setting.partition("=")
            shown = given if name == "-c" and has_value else ("" if name == "-c" else None)
            if read_only_config(key, shown):
                return f"{name} {key}"
    return None


def _verb_option(sub: str, rest: list[str]) -> str | None:
    for word in takewhile(lambda w: w != "--", rest):
        name = word.split("=", 1)[0]
        if _abbreviates(name, "--output", "--ou"):
            return "--output"
        if sub != "grep":
            continue
        if _abbreviates(name, "--open-files-in-pager", "--op"):
            return "--open-files-in-pager"
        if _opens_pager(word):
            return "-O"
    return None


def _abbreviates(name: str, option: str, shortest: str) -> bool:
    return name.startswith(shortest) and option.startswith(name)


def _opens_pager(word: str) -> bool:
    if not word.startswith("-") or word.startswith("--"):
        return False
    return "O" in takewhile(lambda letter: letter not in _GREP_VALUE_LETTERS, word[1:])
