import os

from harness_guard.resolve import resolve

# GNU tar's short options that take a value (tar --help). In a cluster the letters after one of these are its value
# (`-fx` names the archive `x`), not more options.
_TAKES = set("bCfFgHIKLNTVX")
_LONG = {"--extract": "x", "--get": "x", "--to-stdout": "O"}


def tar_targets(words, folder):
    """The folders a tar among `words` extracts into, as absolute paths: each -C / --directory folder (`-C D`, `-CD`,
    `--directory D`, `--directory=D`), resolved against the one before it as tar changes into each in turn, else
    `folder`, where it runs. [] when it is not tar, not extracting (an `x` in a short cluster or in an old-style
    first word such as `xf`, `--extract`, `--get`), or extracting to stdout (-O, --to-stdout)."""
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
    """The option letters tar's `args` set (long ones by their short letter, extract and to-stdout only) and its
    -C / --directory values in order."""
    flags, dirs, i = "", [], 0
    while i < len(args):
        word = args[i]
        i += 1
        if word.startswith("--"):
            name, eq, value = word.partition("=")
            flags += _LONG.get(name, "")
            if name == "--directory":
                if not eq and i < len(args):
                    value, i = args[i], i + 1
                dirs.append(value)
        elif word.startswith("-"):
            k = next((k for k, c in enumerate(word[1:], 1) if c in _TAKES), len(word))
            flags += word[1:k + 1]
            value = word[k + 1:]
            if k < len(word) and not value and i < len(args):
                value, i = args[i], i + 1
            if word[k:k + 1] == "C":
                dirs.append(value)
    return flags, dirs
