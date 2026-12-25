import os
import re
from collections.abc import Mapping

from dan.hooks.words.shell_value import shell_value
from dan.hooks.words.tokens import tokens
from dan.hooks.words.wrapper_options import wrapper_options

_SPAN = re.compile(r"\$\((.*)\)|`(.*)`", re.S)
_OPERATOR = re.compile(r"[;&|<>()]+")
_LONGS = {"--directory": "d", "--quiet": "q", "--dry-run": "u", "--tmpdir": "#"}


def _as_typed(name, value, line):
    """`value`, or the substitution `line` gives `name` when `value` is the lone `$` tokens() leaves of an unquoted
    `NAME=$(...)`. It stays `$` unless every `NAME=$(` in `line` has the same text and ends its word at the `)`."""
    spans = set(re.findall(rf"(?<!\w){name}=\$\((?:([^()]*)\)(?=[\s;&|)]|$))?", line)) if value == "$" else ()
    return f"$({spans.pop()})" if len(spans) == 1 else value


def _mktemp_words(value):
    """The words of the one plain mktemp command the substitution `value` runs; [] for anything else."""
    span = _SPAN.fullmatch(value)
    try:
        words = tokens(span[1] or span[2] or "") if span else []
    except ValueError:
        return []
    return [] if words[:1] != ["mktemp"] or any(map(_OPERATOR.fullmatch, words)) else words


def mktemp_value(name: str, value: str, line: str, variables: Mapping[str, str]) -> str | None:
    """A path standing for the new folder when `value`, given to `name` on the command line `line`, is exactly one
    `$(mktemp -d ...)`: its template; that template, or a new name, in the folder of -p or --tmpdir=; else a new name
    in `variables`' TMPDIR (/tmp when unset), which -t only prefixes. None for any other value, an option not read
    here, more than one name, or a path that needs a variable `variables` does not hold."""
    words = _mktemp_words(_as_typed(name, value, line))
    i, opts = wrapper_options(words, 1, "pt", "", _LONGS, "dqu")
    templates = words[i:]
    names = templates + ([opts["t"]] if "t" in opts else [])
    if "d" not in opts or None in opts or len(names) > 1:
        return None
    folder = opts.get("p") or opts.get("#") or variables.get("TMPDIR") or "/tmp"
    if templates and not opts.keys() & {"p", "#"}:
        folder = ""
    return shell_value(os.path.join(folder, *(names or ["tmp.XXXXXXXXXX"])), variables)
