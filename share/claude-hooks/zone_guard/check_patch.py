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
# Judged: -i patchfile, -o out-file and -r rej-name, which name files, and the backup and reject files patch
# builds from -B backup-prefix, -Y prefix and -z backup-ext, or its default ".orig" suffix, and the reject file, the
# output name plus ".rej" (_backups). -d's folder is judged and joined to the rest; every other value (-p 1,
# -D symbol, ...) is not a path.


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
    """The backup and reject files patch makes for `backed` (the FILE operands and -o values, as given) from the
    last -B, -Y and -z in `vals` (patch keeps one of each), each through as_file. The suffix is the -z value, else
    patch's default ".orig"; -B makes patch ignore -z for every name (patch.1); with -B each name is judged both
    bare and with ".orig". -B v makes v + p; -Y v makes v + basename(p) + the suffix, beside p; with neither,
    p + the suffix; both -B and -Y given, both names are judged. patch backs up on -b and, by default, when a hunk
    fails or needs fuzz (patch.1, --backup-if-mismatch), which the guard cannot know, so a backup is judged on
    every run. With no -r in `vals`, patch writes rejects to the output name + ".rej" (patch.1): the FILE, or the
    -o value when given. p + ".rej" is judged for every FILE and -o value, which covers the output name and
    over-judges FILE.rej under -o; they follow the backups. With no file named, patch takes names from the diff's
    headers, so the -B or -Y value alone is judged, the best the guard can see."""
    b, y, z = (vals.get(c, [None])[-1] for c in "BYz")
    if not backed:
        return [as_file(v) for v in (b, y) if v is not None]
    # patch.1's -z entry names ".orig" as the extension -z replaces, so with -z ignored under -B the default ".orig"
    # still applies by the page; both forms are judged in case the binary differs.
    suffixes = ("", ".orig") if b is not None else (z if z is not None else ".orig",)
    names = []
    for p in backed:
        stems = ([b + p] if b is not None else []) + (
            [os.path.join(os.path.dirname(p), y + os.path.basename(p))] if y is not None else [])
        names += [s + x for s in stems or [p] for x in suffixes]
    if "r" not in vals:
        names += [p + ".rej" for p in backed]
    return [as_file(n) for n in names]


def check_patch(args, cwd):
    """Judges, with check_write, each file the patch command line `args` (run from `cwd`) writes or reads: every
    FILE operand (after "--" every word), the values of -i/--input, -o/--output and -r/--reject-file, each through
    as_file (getopt takes the next word as a value even when it starts with "-"), and the backup and reject files
    of the FILE operands and -o values (_backups). patch changes into each -d/--directory DIR in turn before anything
    else, so each DIR is taken from the folder the one before set and a relative path is judged inside the final
    folder. That folder is judged too: with no FILE operand, patch takes the files it writes there from the
    diff's headers."""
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
