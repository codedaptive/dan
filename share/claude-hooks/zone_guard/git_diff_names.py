import os
import re

# The escapes git's unquote_c_style reads after a backslash in a quoted name, besides three octal digits.
_ESCAPES = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, '"': 34, "\\": 92}
_OCTAL = re.compile(r"[0-3][0-7]{2}")
# The header lines whose name git apply writes or deletes, and whether its leading components are stripped by -p
# (`---`, `+++`, `diff --git`) or by one fewer (rename and copy lines: apply.c passes p_value - 1 for them).
# `copy from` is left out: git only reads that file.
_HEADERS = (("--- ", True), ("+++ ", True), ("diff --git ", True), ("rename from ", False), ("rename to ", False),
            ("copy to ", False))


def _unquote(s):
    """The C-quoted name at the start of `s` (which starts with `"`), unquoted as git's unquote_c_style does, and
    the text after its closing quote; None when the quoting is broken, which git reads as no quoted name."""
    out, i = bytearray(), 1
    while i < len(s):
        c = s[i]
        if c == '"':
            return out.decode(errors="surrogateescape"), s[i + 1:]
        if c != "\\":
            out += c.encode(errors="surrogateescape")
            i += 1
        elif s[i + 1:i + 2] in _ESCAPES:
            out.append(_ESCAPES[s[i + 1]])
            i += 2
        elif _OCTAL.match(s, i + 1):
            out.append(int(s[i + 1:i + 4], 8))
            i += 4
        else:
            return None
    return None


def _name(rest):
    """The name a `---`, `+++`, rename or copy line gives after its marker: C-unquoted when quoted, else the text up
    to the first tab, as git's find_name reads it."""
    quoted = _unquote(rest) if rest.startswith('"') else None
    return quoted[0] if quoted else rest.split("\t")[0]


def _skip(name, strip):
    """`name` past `strip` leading components, as git's skip_tree_prefix reads it: None when it has too few, or when
    it starts with `/` under -p0 or -p1."""
    return None if name.startswith("/") and strip <= 1 else _stripped(name, strip)


def _equal_split(rest, strip):
    """The unstripped b-side of the unquoted `diff --git` remainder `rest`, split as git's git_header_name splits it:
    at the first space or tab past the a-side's `strip` skipped components where the text after it, skipped the same
    way, equals the text before it. None when no split matches, as git then takes no name from the line."""
    a = _skip(rest, strip)
    if a is None:
        return None
    return next((a[j + 1:] for j, c in enumerate(a) if c in " \t" and _skip(a[j + 1:], strip) == a[:j]), None)


def _b_side(rest, strip):
    """The b-side name of a `diff --git` line, unstripped, `rest` its text after the marker and `strip` the -p count
    that chooses the split: the second quoted name when the names are quoted, the text after a quoted a-side, else
    git's equal split (_equal_split), else the whole remainder from the first ` b/`, which over-judges a rename
    header whose rename lines give its names. None when there is no b-side to find."""
    if rest.startswith('"'):
        quoted = _unquote(rest)
        after = quoted[1].lstrip(" \t") if quoted else ""
    elif '"' in rest:       # git quotes a name holding `"`, so an unquoted a-side has none
        after = rest[rest.index('"'):]
    else:
        cut = rest.find(" b/")
        return _equal_split(rest, strip) or (rest[cut + 1:] if cut >= 0 else None)
    return _name(after) or None


def _stripped(name, strip):
    """`name` with `strip` leading components removed, each `/` ending one (git counts every slash); None when it
    has no more than that, as git then takes no name from the line."""
    parts = name.split("/")
    return "/".join(parts[strip:]) if len(parts) > strip else None


def _line_name(line, strip):
    """The name git apply writes or deletes that the diff line `line` gives under -p `strip`, or None; a
    `diff --git` remainder holding a NUL byte on either side is given whole, and a quoted a-side holding one
    (`\\000`) is given unquoted."""
    head, full = next(((h, full) for h, full in _HEADERS if line.startswith(h)), ("", True))
    rest = line[len(head):]
    if head == "diff --git ":
        quoted = _unquote(rest) if rest.startswith('"') else None
        nul = next((t for t in (rest, quoted and quoted[0]) if t and "\0" in t), None)
        if nul:
            return nul
    name = (_b_side(rest, strip) if head == "diff --git " else _name(rest)) if head else None
    if not name or name == "/dev/null":
        return None
    return name if "\0" in name else _stripped(name, strip if full else max(strip - 1, 0))


def git_diff_names(path, strip):
    """Every name git apply writes or deletes from the diff file at `path` under -p `strip` (an int): the names of
    `--- ` and `+++ ` lines (not /dev/null), the b-side of `diff --git` lines (_b_side), and the names of
    `rename from`, `rename to` and `copy to` lines, each C-unquoted when in double quotes. The `---`, `+++` and
    `diff --git` names drop `strip` leading components, the rename and copy names strip - 1 (none under -p0), as
    git's apply.c does; a name holding a NUL byte is given whole, unstripped, and a `diff --git` line whose text holds
    a raw NUL byte, on either side, gives that whole text, and one whose quoted a-side holds a NUL (`\\000`) gives that
    a-side unquoted, so a NUL in a component -p drops still reaches the NUL refusal. Every line of the file is read,
    hunk bodies too, so a hunk line that starts like a header is also taken as a name (over-judging). None when
    `path` is not a regular file or cannot be read: a FIFO or a device is never opened, so the guard cannot hang on
    it."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            text = f.read().decode(errors="surrogateescape")
    except OSError:
        return None
    return [n for n in (_line_name(line, strip) for line in text.split("\n")) if n]

