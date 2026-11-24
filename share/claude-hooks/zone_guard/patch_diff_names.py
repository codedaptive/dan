import os
import re

# The header lines patch takes file names from (patch.1, Filename Determination): unified `---`/`+++`, context
# `***`/`---`, and `Index:`.
_HEADERS = ("--- ", "+++ ", "*** ", "Index: ")
# A context diff's hunk range line (`*** 1,5 ****`, `--- 1,5 ----`), which starts like a header but names no file.
_RANGE = re.compile(r"\d+(,\d+)? (\*{4}|-{4})")
# A header name: patch skips, then ends it at, C-locale whitespace (space, \t, \v, \f, \r; \n ends the line), not
# at the other characters str.split() also splits at (\x1c-\x1f, \x85, ...): checked on this patch, Apple 2.0-12u11.
_NAME = re.compile(r"[ \t\v\f\r]*([^ \t\v\f\r]*)")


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
    each line that starts, after any leading whitespace (checked on this patch, Apple 2.0-12u11), with `--- `,
    `+++ `, `*** ` or `Index: ` gives the text after that marker up to the first C-locale whitespace (_NAME), taken as
    written, with no quoting (checked on this patch, Apple 2.0-12u11), skipping /dev/null and context hunk ranges.
    A name holding a NUL byte is given whole, unstripped, so a NUL in a component -p drops still reaches the NUL
    refusal. Every line of the file is read, hunk bodies too, so a removed or added line whose text begins "-- " or
    "++ ", or a context line whose text begins with a marker, is also taken as a name (over-judging). None when
    `path` is not a regular file or cannot be read: a FIFO or a device such as /dev/zero is never opened, so the guard
    cannot hang on it."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            text = f.read().decode(errors="surrogateescape")
    except OSError:
        return None
    names = []
    for line in text.split("\n"):
        line = line.lstrip()
        head = next((h for h in _HEADERS if line.startswith(h)), "")
        rest = line[len(head):] if head else ""
        name = _NAME.match(rest).group(1)
        if name and name != "/dev/null" and not _RANGE.fullmatch(rest.strip()):
            names += [name] if "\0" in name else _stripped(name, strip)
    return names
