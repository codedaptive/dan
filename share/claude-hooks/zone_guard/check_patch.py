import os

from zone_guard.as_file import as_file
from zone_guard.check_write import check_write
from zone_guard.long_option import long_option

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
# Judged: -i patchfile, -o out-file and -r rej-name, which name files, and the backup files patch builds from
# -B backup-prefix, -Y prefix and -z backup-ext (_backups). -d's folder is judged and joined to the rest; every
# other value (-p 1, -D symbol, ...) is not a path.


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


def _backups(backed, vals):
    """The backup files patch builds for `backed` (the FILE operands and -o values, as given) from the last -B, -Y
    and -z in `vals` (patch keeps one of each), each through as_file. -B v makes v + p; -Y v makes v + basename(p)
    + the -z suffix, beside p; -z s with neither makes p + s. -B makes patch ignore -z for every name (patch.1), so
    with -B the -Y name has no suffix. Both -B and -Y given: both names are judged. With no file named, patch takes
    names from the diff's headers, so the -B or -Y value alone is judged, the best the guard can see. Without -z
    the names lack patch's default ".orig" suffix, and the default backup p.orig is not judged: ".orig" has no "/",
    so that file sits in the same folder as the name judged, and the wall decision is the same."""
    b, y, z = (vals.get(c, [None])[-1] for c in "BYz")
    z = None if b is not None else z
    if not backed:
        return [as_file(v) for v in (b, y) if v is not None]
    names = []
    for p in backed:
        if b is not None:
            names.append(b + p)
        if y is not None:
            names.append(os.path.join(os.path.dirname(p), y + os.path.basename(p) + (z or "")))
        if z is not None and y is None:
            names.append(p + z)
    return [as_file(n) for n in names]


def check_patch(args, cwd):
    """Judges, with check_write, each file the patch command line `args` (run from `cwd`) writes or reads: every
    FILE operand (after "--" every word), the values of -i/--input, -o/--output and -r/--reject-file, each through
    as_file (getopt takes the next word as a value even when it starts with "-"), and the backup files of the FILE
    operands and -o values (_backups). patch changes into each -d/--directory DIR in turn before anything else, so
    each DIR is taken from the folder the one before set and a relative path is judged inside the final folder.
    That folder is judged too: with no FILE operand, patch takes the files it writes there from the diff's headers."""
    files, vals, folder, i = [], {}, "", 0
    while i < len(args):
        w = args[i]
        i += 1
        if w == "--":
            files += args[i:]
            break
        if not w.startswith("-"):
            files.append(w)
            continue
        letter, val, i = _option(w, args, i)
        if letter == "d" and val is not None:
            folder = os.path.join(folder, as_file(val))
        elif val is not None:
            vals.setdefault(letter, []).append(val)
    backed = files + vals.get("o", [])
    named = [as_file(p) for p in backed + vals.get("i", []) + vals.get("r", [])]
    for p in named + _backups(backed, vals):
        check_write(os.path.join(folder, p), cwd, "patch")
    if folder:      # after the files, so a refusal names the file when there is one
        check_write(folder, cwd, "patch")
