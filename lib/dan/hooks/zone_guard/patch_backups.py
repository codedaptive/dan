import os

from dan.hooks.zone_guard.as_file import as_file

# The -V/--version-control values (patch.1) that make no numbered backup; a unique abbreviation counts as the value.
_NOT_NUMBERED = ("never", "simple", "none")
_METHODS = ("t", "numbered", "nil", "existing", *_NOT_NUMBERED)


def _numbered(v):
    """False when the -V value `v` names a method that makes no numbered backup (never, simple, none, or a unique
    abbreviation of one); True otherwise, with no -V (None) too: patch.1's -b entry says that by default a file that
    already has a numbered backup gets a numbered one, and PATCH_VERSION_CONTROL or VERSION_CONTROL may ask for them."""
    hits = [m for m in _METHODS if v is not None and m.startswith(v)]
    return not (len(hits) == 1 and hits[0] in _NOT_NUMBERED)


def patch_backups(backed, vals):
    """The backup and reject files patch makes for `backed` (the files it patches: the FILE operands and the names
    read from its diffs' headers, and the -o values, as given) from the last -B, -V, -Y and -z in `vals` (patch keeps
    one of each), each through as_file. The suffix is the -z value, else patch's default ".orig"; -B makes patch
    ignore -z for every name (patch.1); with -B each name is judged both bare and with ".orig". -B v makes v + p;
    -Y v makes v + basename(p) + the suffix, beside p; with neither, p + the suffix; both -B and -Y given, both names
    are judged. patch backs up on -b and, by default, when a hunk fails or needs fuzz (patch.1,
    --backup-if-mismatch), which the guard cannot know, so a backup is judged on every run. With no -r in `vals`,
    patch writes rejects to the output name + ".rej" (patch.1): the file patched, or the -o value when given.
    p + ".rej" is judged for every name in `backed`, which covers the output name and over-judges FILE.rej under
    -o; they follow the backups. Numbered backups (-V t, numbered, nil or existing, and patch's default) are named
    p.~N~ beside p, judged as p + ".~1~" after the rejects: patch.1 says -B overrides -V, so there are none with -B;
    it says -z replaces only ".orig", so -z does not change them; it does not say whether -Y applies to them, so
    with -Y the -Y name + ".~1~" is judged as well. With `backed` empty (no FILE, no -o, and no name read from a
    diff), the -B or -Y value alone is judged."""
    b, v, y, z = (vals.get(c, [None])[-1] for c in "BVYz")
    if not backed:
        return [as_file(w) for w in (b, y) if w is not None]
    # patch.1's -z entry names ".orig" as the extension -z replaces, so with -z ignored under -B the default ".orig"
    # still applies by the page; both forms are judged in case the binary differs.
    suffixes = ("", ".orig") if b is not None else (z if z is not None else ".orig",)
    names, numbered = [], []
    for p in backed:
        based = [os.path.join(os.path.dirname(p), y + os.path.basename(p))] if y is not None else []
        names += [s + x for s in ([b + p] if b is not None else []) + based or [p] for x in suffixes]
        numbered += [s + ".~1~" for s in [p] + based]
    if "r" not in vals:
        names += [p + ".rej" for p in backed]
    if b is None and _numbered(v):
        names += numbered
    return [as_file(n) for n in names]
