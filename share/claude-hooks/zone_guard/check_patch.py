import os

from zone_guard.as_file import as_file
from zone_guard.check_write import check_write
from zone_guard.long_option import long_option
from zone_guard.path_args import path_args

# patch's options, from its man page (/usr/share/man/man1/patch.1, Apple patch 2.0-12u11). It reads them with
# getopt_long: options may come after operands, "--" ends them, a long option may be a unique prefix (--out is
# --output) and short ones may cluster (-fo file). These short options take a value, attached or the next word.
_TAKES_VALUE = "BDdFgioprVxYz"
# The long options that take a value, by their short letter; --quoting-style has none.
_LONG_VALUE = {"--prefix": "B", "--ifdef": "D", "--directory": "d", "--fuzz": "F", "--get": "g", "--input": "i",
               "--output": "o", "--strip": "p", "--reject-file": "r", "--version-control": "V", "--debug": "x",
               "--basename-prefix": "Y", "--suffix": "z", "--quoting-style": ""}
# Every long option the man page lists: a prefix is resolved against all of them, so --ver (--version or
# --version-control) is ambiguous and no option.
_LONG_ALL = (*_LONG_VALUE, "--backup", "--backup-if-mismatch", "--no-backup-if-mismatch", "--check", "--dry-run",
             "--context", "--remove-empty-files", "--ed", "--force", "--help", "--ignore-whitespace", "--forward",
             "--normal", "--reverse", "--quiet", "--silent", "--set-time", "--batch", "--unified", "--version",
             "--set-utc", "--posix")
# -i patchfile, -o out-file and -r rej-name name files, and -B backup-prefix, -Y prefix and -z backup-ext name
# backup files: all are judged. -d's folder is judged and joined to the rest; every other value (-p 1, -D symbol,
# ...) is not a path.
_PATHS = ("i", "o", "r", "B", "Y", "z")


def _option(opt, args, i):
    """The option word `opt` (args[i - 1]): its letter ("" for one taking no value or for --quoting-style), its
    value (None when it takes none, or none is left), and the index after it."""
    if opt.startswith("--"):
        name, eq, val = opt.partition("=")
        hit = long_option(name, _LONG_ALL)
        if hit not in _LONG_VALUE:
            return "", None, i
        letter, val = _LONG_VALUE[hit], val if eq else None
    else:       # a cluster: letters up to the first that takes a value, whose value is the rest or the next word
        k = next((k for k, c in enumerate(opt[1:], 1) if c in _TAKES_VALUE), None)
        if k is None:
            return "", None, i
        letter, val = opt[k], opt[k + 1:] or None
    if val is None and i < len(args):
        val, i = args[i], i + 1
    return letter, val, i


def check_patch(args, cwd):
    """Judges, with check_write, each file the patch command line `args` (run from `cwd`) names: every FILE operand
    (after "--" by path_args' rule) and the values of -i/--input, -o/--output, -r/--reject-file, -B/--prefix,
    -Y/--basename-prefix and -z/--suffix. patch changes into each -d/--directory DIR in turn before anything else,
    so each DIR is taken from the folder the one before set, a relative path is judged inside the final folder, and
    that folder is judged too: patch writes the diff's files there. Each value and DIR goes through as_file: getopt
    takes the next word as a value even when it starts with "-"."""
    paths, folder, i = [], "", 0
    while i < len(args):
        w = args[i]
        i += 1
        if w == "--":
            paths += path_args(args[i - 1:])
            break
        if not w.startswith("-"):
            paths.append(w)
            continue
        letter, val, i = _option(w, args, i)
        if val is None:
            continue
        if letter == "d":
            folder = os.path.join(folder, as_file(val))
        elif letter in _PATHS:
            paths.append(as_file(val))
    for p in paths:
        check_write(os.path.join(folder, p), cwd, "patch")
    if folder:      # after the files, so a refusal names the file when there is one
        check_write(folder, cwd, "patch")
