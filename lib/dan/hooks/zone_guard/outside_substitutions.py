import re

from dan.hooks.words.span_end import span_end
from dan.hooks.words.substitution_spans import SUBSTITUTION

_ESCAPED = re.compile(r'\\([$`"\\])')


def outside_substitutions(text: str) -> str:
    """The shell text `text`, written inside double quotes, as the runner's shell parses it: each outermost command
    substitution the outer shell runs made the literal word SUBSTITUTION, and each one an odd run of backslashes
    escapes kept, with that run halved and the escapes inside the span dropped."""
    out, i = [], 0
    while i < len(text):
        end = span_end(text, i)
        if end is None:
            out.append(text[i])
            i += 1
            continue
        backslashes = i - len(text[:i].rstrip("\\"))
        if backslashes % 2:
            del out[-(backslashes // 2 + 1):]
            out.append(_ESCAPED.sub(r"\1", text[i:end]))
        else:
            out.append(SUBSTITUTION)
        i = end
    return "".join(out)
