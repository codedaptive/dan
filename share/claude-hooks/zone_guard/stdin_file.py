import os

from zone_guard.resolve import resolve


def stdin_file(seg, cwd):
    """The absolute path of the file the segment `seg` (its tokens, redirects included) opens on stdin with its last
    `<` or `0<` redirect, read against `cwd`. None when it has none, when its last stdin redirect is not a plain `<`
    (a here-doc `<<`, here-string `<<<`, `<&`, `<>` or a process substitution `<(`), or when the target is not a
    plain word (`$`, a backtick, or a leading `;&|<>()`), or is relative with cwd None. A digit other than 0 before
    the `<` names another descriptor, not stdin."""
    path = None
    for i, t in enumerate(seg):
        if not t.startswith("<") or (i and seg[i - 1].isdigit() and seg[i - 1] != "0"):
            continue
        target = seg[i + 1] if t == "<" and i + 1 < len(seg) else ""
        plain = target and "$" not in target and "`" not in target and target[0] not in ";&|<>()"
        known = plain and (cwd is not None or os.path.isabs(os.path.expanduser(target)))
        path = resolve(target, cwd) if known else None
    return path
