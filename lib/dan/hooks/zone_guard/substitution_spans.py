SUBSTITUTION = "$SUBSTITUTION"


def _span_end(text, i):
    """The index just past the substitution span starting at index `i` of `text` (`$(` with its parens counted, or a
    backtick to the next one); None when it never closes."""
    if text[i] == "`":
        end = text.find("`", i + 1)
        return None if end < 0 else end + 1
    depth, j = 1, i + 2
    while j < len(text) and depth:
        depth += (text[j] == "(") - (text[j] == ")")
        j += 1
    return None if depth else j


def substitution_spans(text):
    """The shell text `text` with each outermost command substitution span (`$( )` or backticks) made the one word
    SUBSTITUTION, which shell_rewrites reads as rewritten by the shell, and the inner text of each span, in order. A
    span that never closes is left as it is."""
    out, inners, i = [], [], 0
    while i < len(text):
        end = _span_end(text, i) if text.startswith(("$(", "`"), i) else None
        if end is None:
            out.append(text[i])
            i += 1
            continue
        inners.append(text[i + 2:end - 1] if text[i] == "$" else text[i + 1:end - 1])
        out.append(SUBSTITUTION)
        i = end
    return "".join(out), inners
