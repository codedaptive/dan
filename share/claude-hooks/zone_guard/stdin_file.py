import os

from zone_guard.redirect_operator import redirect_operator
from zone_guard.resolve import resolve

# What a segment has on stdin when it is a source the guard cannot read: a here-doc, a here-string, `<&`, `<>`, a
# process substitution or a target it cannot know (stdin_file); a pipe is PIPED below. It differs
# from None, which says nothing is known about stdin, and is falsy like it, so neither is read as a file.
UNREAD = ""


class _Piped:
    def __bool__(self):
        return False


# What a segment has on stdin when a pipe feeds it from anything but `cat FILE...` (judge_segments): a writer reading
# it is refused, never judged by its folder (Orc ruling with finding agent-a0adb6a67f589556a#4). Falsy like UNREAD
# and None, and differs from both.
PIPED = _Piped()


def _descriptor(seg, j):
    """True when the token seg[j] (j may be -1) is a digit other than 0 that redirects the descriptor it names: not
    the target of a redirect operator before it."""
    return j >= 0 and seg[j].isdigit() and seg[j] != "0" and not (j >= 1 and redirect_operator(seg[j - 1]))


def stdin_file(seg, cwd, inherited=None):
    """What the segment `seg` (its tokens, redirects included), run from `cwd`, has on stdin, from its last stdin
    redirect, the last `<` or `0<`: the absolute path of the file a plain `<` opens when its target is a plain word
    (no `$` or backtick, no leading `;&|<>()`) that is absolute or read against a known `cwd`; else UNREAD (a here-doc
    `<<`, a here-string `<<<`, `<&`, `<>`, a process substitution `<(`, or a target it cannot know). With no stdin
    redirect, `inherited`: the stdin of the shell running it, a path, UNREAD, PIPED, or None when nothing is known. A digit
    word other than 0 right before a `<` is read as the descriptor that `<` redirects, so it is not stdin, unless a
    redirect operator stands before the digit, whose target it is (the `1` of `2>&1 < d`); other_readings gives
    judge_segments the reading where the digit is an argument and that `<` is stdin."""
    path = inherited
    for i, t in enumerate(seg):
        if not t.startswith("<") or _descriptor(seg, i - 1):
            continue
        target = seg[i + 1] if t == "<" and i + 1 < len(seg) else ""
        plain = target and "$" not in target and "`" not in target and target[0] not in ";&|<>()"
        known = plain and (cwd is not None or os.path.isabs(os.path.expanduser(target)))
        path = resolve(target, cwd) if known else UNREAD
    return path
