import os
from dan.model.errors import FalsyMarker

from dan.hooks.zone_guard.redirect_operator import redirect_operator
from dan.hooks.zone_guard.resolve import resolve

# What a segment has on stdin when it is a source the guard cannot read: a here-doc, a here-string, `<&`, `<>`, a
# process substitution or a target it cannot know (stdin_file); a pipe is PIPED below. It differs
# from None, which says nothing is known about stdin, and is falsy like it, so neither is read as a file.
UNREAD = ""


# What a segment has on stdin when a pipe feeds it from anything but `cat FILE...` (judge_segments): a writer reading
# it is refused, never judged by its folder. Falsy like UNREAD and None, and differs from both.
PIPED = FalsyMarker()


def _descriptor(seg, j):
    """True when the token seg[j] (j may be -1) is a digit other than 0 that redirects the descriptor it names: not
    the target of a redirect operator before it."""
    return j >= 0 and seg[j].isdigit() and seg[j] != "0" and not (j >= 1 and redirect_operator(seg[j - 1]))


def stdin_file(ctx, seg, cwd, inherited=None):
    path = inherited
    for i, t in enumerate(seg):
        if not t.startswith("<") or _descriptor(seg, i - 1):
            continue
        target = seg[i + 1] if t == "<" and i + 1 < len(seg) else ""
        plain = target and "$" not in target and "`" not in target and target[0] not in ";&|<>()"
        known = plain and (cwd is not None or os.path.isabs(ctx.expand(target)))
        known = known and not (target.startswith("~") and ctx.state.TILDE_QUOTES.get(target) is not False)
        path = resolve(ctx, target, cwd) if known else UNREAD
    return path
