import re

from dan.hooks.zone_guard.redirect_operator import OUTPUT_OPERATOR, redirect_operator


def _writes(op, operand):
    if op == ">&":
        return not re.fullmatch(r"\d+-?|-", operand)
    return op == "<>" or bool(OUTPUT_OPERATOR.fullmatch(op))


def split_redirects(seg: list[str]) -> tuple[list[str], list[str]]:
    words, targets, i = [], [], 0
    while i < len(seg):
        t = seg[i]
        nxt = seg[i + 1] if i + 1 < len(seg) else None
        if t.isdigit() and nxt is not None and redirect_operator(nxt):
            i += 1
            continue
        if redirect_operator(t):
            if nxt and _writes(t, nxt):
                targets.append(nxt)
            i += 2
            continue
        words.append(t)
        i += 1
    return words, targets
