def span_end(text: str, i: int) -> int | None:
    """The index just past the substitution span starting at index `i` of `text` (`$(` with its parens counted, or a
    backtick to the next one); None when none starts there or it never closes."""
    if not text.startswith(("$(", "`"), i):
        return None
    if text[i] == "`":
        end = text.find("`", i + 1)
        return None if end < 0 else end + 1
    depth, j = 1, i + 2
    while j < len(text) and depth:
        depth += (text[j] == "(") - (text[j] == ")")
        j += 1
    return None if depth else j
