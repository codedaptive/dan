import re

from zone_guard.redirect_operator import OUTPUT_OPERATOR


def _is_redirect(t):
    return bool(OUTPUT_OPERATOR.fullmatch(t))


def split_redirects(seg):
    words, targets, i = [], [], 0
    while i < len(seg):
        t = seg[i]
        nxt = seg[i + 1] if i + 1 < len(seg) else None
        if t.isdigit() and nxt is not None and (_is_redirect(nxt) or nxt.startswith("<")):
            i += 1
            continue
        if _is_redirect(t):
            if nxt is not None and not t.endswith("&") and not re.fullmatch(r"[0-9-]+", nxt):
                targets.append(nxt)
            i += 2
            continue
        if t.startswith("<"):
            i += 2
            continue
        words.append(t)
        i += 1
    return words, targets
