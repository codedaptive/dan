from dan.hooks.words.span_end import span_end

SUBSTITUTION = "SUBSTITUTION"
SUBSTITUTION_WORD = "$SUBSTITUTION"


def substitution_spans(text):
    """The shell text `text` with each outermost command substitution span (`$( )` or backticks) made one word that
    the shell rewrites, and the inner text of each span, in order. A span that never closes is left as it is."""
    out, inners, i = [], [], 0
    while i < len(text):
        end = span_end(text, i)
        if end is None:
            out.append(text[i])
            i += 1
            continue
        inners.append(text[i + 2:end - 1] if text[i] == "$" else text[i + 1:end - 1])
        out.append(SUBSTITUTION_WORD)
        i = end
    return "".join(out), inners
