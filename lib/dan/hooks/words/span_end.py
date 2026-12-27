from dan.hooks.words.substitution_scan import SubstitutionScan


def _counted_end(text, i):
    if text[i] == "`":
        end = text.find("`", i + 1)
        return None if end < 0 else end + 1
    depth, j = 1, i + 2
    while j < len(text) and depth:
        depth += (text[j] == "(") - (text[j] == ")")
        j += 1
    return None if depth else j


def span_end(text: str, i: int) -> int | None:
    """The index just past the substitution span (`$( )`, `$(( ))` or backticks) starting at index `i` of `text`, as
    SubstitutionScan reads it: a `)` or backtick that is quoted, escaped or in a comment does not close it. A span the
    scanner cannot read (one running `case`, a here-doc it cannot place) ends where its parens balance, quotes not
    read, and a backtick an odd run of backslashes escapes ends at the next backtick, so the commands inside are
    still judged. None when no span starts at `i` or it never closes."""
    if not text.startswith(("$(", "`"), i):
        return None
    if text[i] == "`" and (i - len(text[:i].rstrip("\\"))) % 2:
        return _counted_end(text, i)
    scan = SubstitutionScan(text)
    scan.joins, scan.i = False, i
    try:
        scan.expansion(False)
    except ValueError:
        return _counted_end(text, i)
    return scan.i
