import os

from dan.hooks.words.long_option import long_option
from dan.hooks.words.real_path import RealPath
from dan.hooks.words.shell_value import shell_value

_TAKES = set("bCfFgHIKLNTVX")
_LONG = {"--extract": "x", "--get": "x", "--to-stdout": "O", "--directory": "C", "--cd": "C"}
_VALUED = {"--block-size", "--blocking-factor", "--cd", "--directory", "--file", "--files-from", "--exclude-from",
           "--exclude", "--include", "--format", "--gid", "--gname", "--group", "--uid", "--uname", "--owner",
           "--newer", "--newer-ctime", "--newer-mtime", "--newer-than", "--newer-ctime-than", "--newer-mtime-than",
           "--older", "--older-ctime", "--older-mtime", "--older-than", "--older-ctime-than", "--older-mtime-than",
           "--options", "--passphrase", "--strip-components", "--use-compress-program"}
_NAMES = set(_LONG) | _VALUED


def tar_targets(words, folder, resolve):
    if not words or os.path.basename(words[0]) not in ("tar", "bsdtar", "gtar"):
        return []
    flags, dirs = _options(_old_style(words[1:]))
    if "x" not in flags or "O" in flags:
        return []
    out = []
    for d in dirs:
        if isinstance(folder, RealPath) or shell_value(folder, {}) is not None:
            folder = d if shell_value(d, {}) is None else resolve(d, folder)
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
    """The option letters tar's `args` set (a long one by its _LONG letter, none for the others) and its -C /
    --directory / --cd values in order. An option that takes its value from the next word takes that word."""
    flags, dirs, i = "", [], 0
    while i < len(args):
        letters, value, takes = _option(args[i])
        i += 1
        if takes and i < len(args):
            value, i = args[i], i + 1
        flags += letters
        if letters[-1:] == "C":
            dirs.append(value)
    return flags, dirs


def _option(word):
    """One of tar's words as (letters, value, takes): the letters it sets, the value glued to it (after a long
    option's `=`, or the rest of a short cluster after a letter in _TAKES), and whether it takes its value from the
    next word instead (a long option in _VALUED with no `=`, or a cluster ending in a letter in _TAKES). A word that
    is no option sets no letters and takes nothing."""
    if word.startswith("--"):
        name, eq, value = word.partition("=")
        option = long_option(name, _NAMES)
        return _LONG.get(option, ""), value, option in _VALUED and not eq
    if not word.startswith("-"):
        return "", "", False
    k = next((k for k, c in enumerate(word[1:], 1) if c in _TAKES), len(word))
    return word[1:k + 1], word[k + 1:], k + 1 == len(word)
