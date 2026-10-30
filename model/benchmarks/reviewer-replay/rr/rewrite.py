"""Path-prefix rewrite for briefs and order snapshots (team-moot paths -> the run root's copy of them)."""
from __future__ import annotations


def rewrite_paths(text: str, mapping: dict[str, str]) -> str:
    """Replace each mapping key (a path prefix) with its value, longest key first.

    One pass over the text: at each position the longest key that matches wins, so a worktree path inside a
    broader prefix is rewritten by its own entry, and a replaced value is never rewritten again.
    """
    keys = sorted((k for k in mapping if k), key=len, reverse=True)
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        for k in keys:
            if text.startswith(k, i):
                out.append(mapping[k])
                i += len(k)
                break
        else:
            out.append(text[i])
            i += 1
    return "".join(out)
