import os

from zone_guard.resolve import resolve

# What a segment has on stdin when it is a source the guard cannot read: a here-doc, a here-string, `<&`, `<>`, a
# process substitution, a target it cannot know (stdin_file), or a pipe (judge_segments, piped_segments). It differs
# from None, which says nothing is known about stdin, and is falsy like it, so neither is read as a file.
UNREAD = ""


def stdin_file(seg, cwd, inherited=None):
    """What the segment `seg` (its tokens, redirects included), run from `cwd`, has on stdin, from its last stdin
    redirect, the last `<` or `0<`: the absolute path of the file a plain `<` opens when its target is a plain word
    (no `$` or backtick, no leading `;&|<>()`) that is absolute or read against a known `cwd`; else UNREAD (a here-doc
    `<<`, a here-string `<<<`, `<&`, `<>`, a process substitution `<(`, or a target it cannot know). With no stdin
    redirect, `inherited`: the stdin of the shell running it, a path, UNREAD, or None when nothing is known. A digit
    word other than 0 right before a `<` is read as the descriptor that `<` redirects, so it is not stdin;
    other_readings gives judge_segments the reading where the digit is an argument and that `<` is stdin."""
    path = inherited
    for i, t in enumerate(seg):
        if not t.startswith("<") or (i and seg[i - 1].isdigit() and seg[i - 1] != "0"):
            continue
        target = seg[i + 1] if t == "<" and i + 1 < len(seg) else ""
        plain = target and "$" not in target and "`" not in target and target[0] not in ";&|<>()"
        known = plain and (cwd is not None or os.path.isabs(os.path.expanduser(target)))
        path = resolve(target, cwd) if known else UNREAD
    return path
