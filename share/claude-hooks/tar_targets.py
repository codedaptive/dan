"""The folders a tar extracts into; harness_guard/part_target.py uses it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zone_guard.long_option import long_option

# GNU tar's short options that take a value (tar --help). In a cluster the letters after one of these are its value
# (`-fx` names the archive `x`), not more options.
_TAKES = set("bCfFgHIKLNTVX")
# The long options judged here, by the short letter each stands for. tar takes a unique prefix of a long option
# (--extr, --dir=D); resolving one against these few can only name an option tar would take too or refuse as
# ambiguous among its full list.
_LONG = {"--extract": "x", "--get": "x", "--to-stdout": "O", "--directory": "C"}


def tar_targets(words, folder, resolve):
    """The folders a tar among `words` extracts into: each -C / --directory folder (`-C D`, `-CD`, `--directory D`,
    `--directory=D`, or a unique prefix such as `--dir=D`), resolved with the caller's `resolve(path, cwd)` against
    the one before it as tar changes into each in turn, else `folder`, where it runs. [] when it is not tar, not
    extracting (an `x` in a short cluster or in an old-style first word such as `xf`, `--extract`, `--get`), or
    extracting to stdout (-O, --to-stdout)."""
    if not words or os.path.basename(words[0]) != "tar":
        return []
    flags, dirs = _options(_old_style(words[1:]))
    if "x" not in flags or "O" in flags:
        return []
    out = []
    for d in dirs:
        folder = resolve(d, folder)
        out.append(folder)
    return out or [folder]


def _old_style(args):
    """tar's arguments with an old-style first word (`xf t`, no `-`) spelled as the short options it stands for, each
    value-taking letter taking the next word in turn (`-x -f t`)."""
    if not args or args[0].startswith("-"):
        return args
    out, values = [], args[1:]
    for letter in args[0]:
        out.append("-" + letter)
        if letter in _TAKES and values:
            out.append(values.pop(0))
    return out + values


def _options(args):
    """The option letters tar's `args` set (long ones by their _LONG letter) and its -C / --directory values in
    order."""
    flags, dirs, i = "", [], 0
    while i < len(args):
        letters, value, glued = _option(args[i])
        i += 1
        if letters[-1:] in _TAKES and not glued and i < len(args):
            value, i = args[i], i + 1
        flags += letters
        if letters[-1:] == "C":
            dirs.append(value)
    return flags, dirs


def _option(word):
    """One of tar's words as (letters, value, glued): the letters it sets, the value glued to its last one (after a
    long option's `=`, or the rest of a short cluster after a letter in _TAKES), and whether one was glued. A word
    that is no option sets no letters."""
    if word.startswith("--"):
        name, eq, value = word.partition("=")
        return _LONG.get(long_option(name, _LONG), ""), value, bool(eq)
    if not word.startswith("-"):
        return "", "", False
    k = next((k for k, c in enumerate(word[1:], 1) if c in _TAKES), len(word))
    return word[1:k + 1], word[k + 1:], k + 1 < len(word)
