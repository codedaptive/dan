"""The function bodies of a shell script."""
import re

# `name() {` or `function name {` (with or without `()`), the `{` on the same line or a later one.
_HEAD = re.compile(r"(?m)^[ \t]*(?:function[ \t]+[A-Za-z_][\w-]*(?:[ \t]*\(\))?|[A-Za-z_][\w-]*[ \t]*\(\))\s*\{")


def function_spans(masked: str) -> list[tuple[int, int]]:
    """(start, end) of each function body in text whose quotes, comments and ${...} are already blanked (so every
    brace left is the script's own): from just past the opening `{` to its matching `}` by brace depth, or to the
    end of the text when it has none."""
    spans = []
    for m in _HEAD.finditer(masked):
        depth, k = 1, m.end()
        while k < len(masked) and depth:
            depth += {"{": 1, "}": -1}.get(masked[k], 0)
            k += 1
        spans.append((m.end(), k))
    return spans
