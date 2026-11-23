import os

from zone_guard.as_file import as_file
from zone_guard.check_write import check_write
from zone_guard.deny import deny
from zone_guard.long_option import long_option
from zone_guard.patch_diff_names import patch_diff_names
from zone_guard.resolve import resolve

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
# output name plus ".rej" (_backups). -d's folder is judged and joined to the rest; -p's count says which names
# patch takes from a diff's headers (patch_diff_names); every other value (-D symbol, ...) is not a path.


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
    """The backup and reject files patch makes for `backed` (the files it patches: the FILE operands and the names
    read from its diffs' headers, and the -o values, as given) from the last -B, -Y and -z in `vals`
    (patch keeps one of each), each through as_file. The suffix is the -z value, else patch's default ".orig"; -B
    makes patch ignore -z for every name (patch.1); with -B each name is judged both bare and with ".orig". -B v
    makes v + p; -Y v makes v + basename(p) + the suffix, beside p; with neither, p + the suffix; both -B and -Y
    given, both names are judged. patch backs up on -b and, by default, when a hunk fails or needs fuzz (patch.1,
    --backup-if-mismatch), which the guard cannot know, so a backup is judged on every run. With no -r in `vals`,
    patch writes rejects to the output name + ".rej" (patch.1): the file patched, or the -o value when given.
    p + ".rej" is judged for every name in `backed`, which covers the output name and over-judges FILE.rej under
    -o; they follow the backups. With `backed` empty (no FILE, no -o, and no name read from a diff), the -B or -Y
    value alone is judged."""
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


def _parse(args):
    """The FILE operands of the patch command line `args` (after "--" every word), the other options' values by
    letter, the folder its -d/--directory values chain to (patch changes into each in turn before anything else, so
    each is taken from the folder the one before set), and the first -d value holding `$` or a backtick, else None."""
    files, vals, folder, unknown, i = [], {}, "", None, 0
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
            unknown = unknown or (val if "$" in val or "`" in val else None)
        elif val is not None:
            vals.setdefault(letter, []).append(val)
    return files, vals, folder, unknown


def _diff_names(files, vals, folder, cwd, stdin):
    """Every name patch_diff_names reads (under the last -p) from the diffs patch reads, for the guard to judge
    whichever listing it comes from, and whether a source that counts could not be read. The sources are each -i
    value but "-", read in `folder`; with no -i, the second FILE operand (the patchfile); and `stdin` (stdin_file's
    answer) when there is neither or one is "-". An unread source counts when it is stdin_file's UNREAD or a path
    that cannot be read, or with no FILE operand, whatever it is; stdin None (nothing known about it) beside a FILE
    operand does not, so a bare `patch FILE` does not judge the folder it runs in."""
    given = vals.get("i", []) or files[1:2]
    sources = [resolve(os.path.join(folder, v), cwd) for v in given if v != "-"]
    if not given or "-" in given:
        sources.append(stdin)
    p = vals.get("p", [None])[-1]
    strip = int(p) if p is not None and p.isdigit() else None
    found = [patch_diff_names(s, strip) if s else None for s in sources]      # s: a path, UNREAD or None
    unread = any(names is None and (s is not None or not files) for s, names in zip(sources, found))
    return [n for names in found if names for n in names], unread


def check_patch(args, cwd, stdin=None, process=False):
    """Judges, with check_write, each file the patch command line `args` (run from `cwd`, `stdin` its stdin as
    stdin_file gives it) writes or reads. A process substitution in its segment (`process`) hides its operands and
    is refused; so is a -d folder the guard cannot know, which hides where it writes, unless patch only prints its
    help or version. patch writes each FILE operand; the guard also judges each name its diffs' headers give, a FILE
    operand or not (with a FILE the first listing goes to the FILE, later listings to their own names). Both are
    judged alike: with the values of -o/--output and -r/--reject-file, each through as_file (getopt takes the next
    word as a value even when it starts with "-"), and the backup and reject files of those names and the -o values
    (_backups), in the final -d folder, and then each -i/--input value. A name patch would write that holds `$` or a
    backtick is refused, since patch never expands a header name and check_write skips a path holding `$`. The final
    -d folder is judged after them, and so is the folder patch runs in when a source that counts cannot be read
    (_diff_names)."""
    if process:
        deny("patch with a process substitution: the guard cannot see what it reads or writes")
    if args and all(w == "-v" or long_option(w, _LONG_ALL) in ("--help", "--version") for w in args):
        return
    files, vals, folder, unknown = _parse(args)
    # Orc #10230 narrows Orc's unknown-folder limit (#9457) for patch alone: where any other command's unknown folder
    # skips its relative paths, patch's is refused, since a diff it reads can name any file there.
    if unknown is not None or (cwd is None and not os.path.isabs(folder)):
        deny("patch in an unknown folder" + (f" `{unknown}`" if unknown else ""))
    names, unreadable = _diff_names(files, vals, folder, cwd, stdin)
    backed = files + names + vals.get("o", [])
    writes = [as_file(p) for p in backed + vals.get("r", [])] + _backups(backed, vals)
    hidden = next((p for p in writes if "$" in p or "`" in p), None)
    if hidden is not None:
        deny(f"patch writing `{hidden}`: a name holding `$` or a backtick, which patch takes as written")
    for p in writes + [as_file(v) for v in vals.get("i", [])]:
        check_write(os.path.join(folder, p), cwd, "patch")
    if folder or unreadable:      # after the files, so a refusal names the file when there is one
        check_write(folder or ".", cwd, "patch")
