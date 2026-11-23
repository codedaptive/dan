import os
import re

# The header lines patch takes file names from (patch.1, Filename Determination): unified `---`/`+++`, context
# `***`/`---`, and `Index:`.
_HEADERS = ("--- ", "+++ ", "*** ", "Index: ")
# A context diff's hunk range line (`*** 1,5 ****`, `--- 1,5 ----`), which starts like a header but names no file.
_RANGE = re.compile(r"\d+(,\d+)? (\*{4}|-{4})")


def _stripped(name, strip):
    """The names patch may take from the header name `name` under -p `strip`: with a number, the name with that many
    leading `/`-separated components removed (none when it has no more than that); with None (no -p), the basename
    and, for a relative name, the whole name, since patch uses the whole name when its folders exist."""
    if strip is None:
        return [os.path.basename(name)] + ([name] if not os.path.isabs(name) else [])
    parts = re.split("/+", name)
    return ["/".join(parts[strip:])] if len(parts) > strip else []


def patch_diff_names(path, strip):
    """The target names in the diff file at `path`, as patch reads them with -p `strip` (an int, or None for no -p):
    each `--- `, `+++ `, `*** ` and `Index: ` line's name, up to its first tab and without trailing whitespace,
    skipping /dev/null and context hunk ranges. Every line of the file is read, hunk bodies too, so a removed line
    beginning "-- " is also taken as a name (over-judging). None when the file cannot be read."""
    try:
        with open(path, "rb") as f:
            text = f.read().decode(errors="surrogateescape")
    except OSError:
        return None
    names = []
    for line in text.splitlines():
        head = next((h for h in _HEADERS if line.startswith(h)), None)
        name = head and line[len(head):].split("\t", 1)[0].rstrip()
        if name and name != "/dev/null" and not _RANGE.fullmatch(name):
            names += _stripped(name, strip)
    return names
