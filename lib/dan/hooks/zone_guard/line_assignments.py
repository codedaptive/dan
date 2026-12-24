"""The VAR=value assignments a command line makes, for SPEC-branch-flow-v5.5 §8's read-only git rule: only words in
prefix or assignment position count, never an argument, and quoted text is data except a line the command runs."""
import os
import re
from itertools import groupby

from dan.hooks.words.runner_command import RUNNER_COMMAND
from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.parallel_command import parallel_command

_SEPARATORS = ";&|(){}`\n"
_ASSIGNMENT = re.compile(r"([A-Za-z_]\w*)\+?=(.*)", re.S)
_DECLARERS = frozenset({"export", "declare", "typeset", "readonly", "local"})
_KEYWORDS = frozenset({"then", "do", "else", "elif", "if", "while", "until", "!"})


def line_assignments(line: str, depth: int = 0) -> list[tuple[str, str]]:
    """The (name, value) pairs `line` assigns, in order: each command's VAR=value prefixes (wrappers and env read as
    strip_prefix reads them) and the operands of export and its kin, then those of each line a command runs (a
    shell's script, a runner's line, eval's words, parallel's command); [] for a line tokens() cannot read (the
    guard refuses such a line on its own)."""
    try:
        words = tokens(line)
    except ValueError:
        return []
    found = []
    for separator, group in groupby(words, key=lambda w: bool(w) and not w.strip(_SEPARATORS)):
        if separator:
            continue
        envs, rest, lines = _command(list(group))
        found += [(name, value) for name, value in envs.items() if not name.startswith(" ")]
        name = os.path.basename(rest[0]) if rest else ""
        if name in _DECLARERS:
            found += [(m.group(1), m.group(2)) for w in rest[1:] if (m := _ASSIGNMENT.fullmatch(w))]
        elif name == "eval":
            lines.append(" ".join(rest[1:]))
        elif name == "parallel":
            lines += parallel_command(rest[1:], placeholder_refused=False) or []
        if depth < 4:
            for inner in lines:
                if inner and inner not in (RUNNER_COMMAND, SHELL_STDIN):
                    found += line_assignments(inner, depth + 1)
    return found


def _command(segment: list[str]) -> tuple[dict, list[str], list[str]]:
    while segment and segment[0] in _KEYWORDS:
        segment = segment[1:]
    try:
        envs, rest = strip_prefix(segment)
    except ValueError:
        return {}, segment, []
    lines = [envs[key] for key in (" split", " shell") if isinstance(envs.get(key), str)]
    return envs, list(rest), lines
