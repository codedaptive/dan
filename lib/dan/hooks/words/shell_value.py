"""The value of one shell word once its variables are expanded, or None when the guard cannot know it; folder_step.py,
git_folder.py, git_globals.py, tar_targets.py, harness_guard/ and zone_guard/expand_target.py use it."""
import re
from collections.abc import Mapping
from string import Template

_RUN_BEFORE_DOLLAR = re.compile(r"(\\+)\$")


def _pieces(word):
    """`word` cut into (text, expands) pieces at each backslash run directly before a `$`: a run of k gives k // 2
    literal backslashes, and when k is odd the `$` after it is literal too; with k even the `$` starts the next piece
    that expands. Every other backslash stays as tokens() gave it."""
    pieces, start = [], 0
    for run in _RUN_BEFORE_DOLLAR.finditer(word):
        count = len(run[1])
        pieces += [(word[start:run.start()], True), ("\\" * (count // 2) + "$" * (count % 2), False)]
        start = run.end() - (count % 2 == 0)
    return pieces + [(word[start:], True)]


def shell_value(word: str, variables: Mapping[str, str]) -> str | None:
    r"""Expand known $NAME and ${NAME} references; a backslash run directly before a `$` is read in pairs (`\\$X` is a
    backslash then $X, `\$X` the literal `$X`), and every other backslash is kept.

    Any other `$` or backtick left after substitution makes the word unknown, even before `..`.
    The zone guard's tokens have lost their quotes, so a single-quoted `$X` is expanded there too;
    the harness guard protects it with a stand-in first (quoted_literal.py).
    """
    out = []
    for text, expands in _pieces(word):
        value = Template(text).safe_substitute(variables) if expands else text
        if expands and ("$" in value or "`" in value):
            return None
        out.append(value)
    return "".join(out)
