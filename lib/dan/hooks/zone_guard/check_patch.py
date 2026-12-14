from functools import partial
import os

from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.deny import deny
from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.patch_backups import patch_backups
from dan.hooks.zone_guard.patch_diff_names import patch_diff_names
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED

_TAKES_VALUE = "BDdFgioprVxYz"
_LONG_VALUE = {"--prefix": "B", "--ifdef": "D", "--directory": "d", "--fuzz": "F", "--get": "g", "--input": "i",
               "--output": "o", "--strip": "p", "--reject-file": "r", "--version-control": "V", "--debug": "x",
               "--basename-prefix": "Y", "--suffix": "z", "--quoting-style": ""}
_LONG_ALL = (*_LONG_VALUE, "--backup", "--backup-if-mismatch", "--no-backup-if-mismatch", "--check", "--dry-run",
             "--context", "--remove-empty-files", "--ed", "--force", "--help", "--ignore-whitespace", "--forward",
             "--normal", "--reverse", "--quiet", "--silent", "--set-time", "--batch", "--unified", "--version",
             "--set-utc", "--posix")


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


def _paths(folder, words, cwd, strict):
    for word in words:
        path = os.path.join(folder, word)
        if not strict:
            if any(c in path for c in "\0$`"):
                continue
            if cwd is None and not os.path.isabs(path):
                continue
        yield path


def _diff_names(ctx, files, vals, folder, cwd, stdin, strict):
    """Every name patch_diff_names reads (under the last -p) from the diffs patch reads, for the guard to judge
    whichever listing it comes from, and whether a source that counts could not be read. The sources are each -i
    value but "-", read in `folder`; with no -i, the second FILE operand (the patchfile); and `stdin` (stdin_file's
    answer) when there is neither or one is "-". A `stdin` that is stdin_file's PIPED (a pipe from anything but
    `cat FILE...`) is refused there, since patch would write what the guard cannot read. An unread source counts
    when it is stdin_file's UNREAD or a path that cannot be read, or with no FILE operand, whatever it is; stdin None
    (nothing known about it) beside a FILE operand does not, so a bare `patch FILE` does not judge the folder it runs
    in. A source whose diffs give a name holding a NUL byte is refused, naming the source."""
    given = vals.get("i", []) or files[1:2]
    inputs = (v for v in given if v != "-")
    sources = [resolve(ctx, path, cwd) for path in _paths(folder, inputs, cwd, strict)]
    if not given or "-" in given:
        if strict and stdin is PIPED:
            deny("patch reading a pipe the guard cannot read: use patch -i FILE or patch < FILE")
        sources.append(stdin)
    p = vals.get("p", [None])[-1]
    strip = int(p) if p is not None and p.isdigit() else None
    found = [patch_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict:
        refuse_nul_names("patch", sources, found)
    unread = any(names is None and (s is not None or not files) for s, names in zip(sources, found))
    return [n for names in found if names for n in names], unread


def _writes(files, names, vals, strict):
    backed = files + names + vals.get("o", [])
    writes = [as_file(p) for p in backed + vals.get("r", [])] + patch_backups(backed, vals)
    if strict:
        hidden = next((p for p in writes if "$" in p or "`" in p), None)
        if hidden is not None:
            deny(f"patch writing `{hidden}`: a name holding `$` or a backtick, which patch takes as written")
    return writes


def check_patch(ctx, args, cwd, stdin=None, process=False, *, judge=None, strict: bool = True):
    """Pass to `judge` (default check_write) each file the patch command line `args` (run from `cwd`, `stdin` as
    stdin_file gives it) writes or reads. A process substitution in its segment (`process`) hides its operands and
    is refused; so is a -d folder the guard cannot know, which hides where it writes, unless patch only prints its
    help or version. patch writes each FILE operand; the guard also judges each name its diffs' headers give, a FILE
    operand or not (with a FILE the first listing goes to the FILE, later listings to their own names). Both are
    judged alike: with the values of -o/--output and -r/--reject-file, each through as_file (getopt takes the next
    word as a value even when it starts with "-"), and the backup and reject files of those names and the -o values
    (patch_backups), in the final -d folder, and then each -i/--input value. A name patch would write that holds `$`
    or a backtick is refused, since patch never expands a header name (the judge receives `literal=True`)
    and the guard will not read it as a shell word. The
    final -d folder is judged after them, and so is the folder patch runs in when a source that counts cannot be read
    (a here-doc, a here-string, a missing file: _diff_names); a pipe it reads from anything but `cat FILE...` is
    refused (_diff_names), and so is a source whose diffs give a name holding a NUL byte (_diff_names)."""
    if judge is None:
        judge = partial(check_write, ctx)
    if strict and process:
        deny("patch with a process substitution: the guard cannot see what it reads or writes")
    if args and all(w == "-v" or long_option(w, _LONG_ALL) in ("--help", "--version") for w in args):
        return
    files, vals, folder, unknown = _parse(args)
    if strict and (unknown is not None or (cwd is None and not os.path.isabs(folder))):
        deny("patch in an unknown folder" + (f" `{unknown}`" if unknown else ""))
    names, unreadable = _diff_names(ctx, files, vals, folder, cwd, stdin, strict)
    for path in _paths(folder, _writes(files, names, vals, strict), cwd, strict):
        judge(path, cwd, "patch", literal=True)
    for path in _paths(folder, map(as_file, vals.get("i", [])), cwd, strict):
        judge(path, cwd, "patch")
    if folder or unreadable:
        for path in _paths("", [folder or "."], cwd, strict):
            judge(path, cwd, "patch")
