import os

from zone_guard.resolve import resolve


def stdin_file(seg, cwd, inherited=None):
    """The absolute path of the file the segment `seg` (its tokens, redirects included) opens on stdin with its last
    `<` or `0<` redirect, read against `cwd`; `inherited` (the stdin of the shell running it, None when unknown) when
    it has none. None when its last stdin redirect is not a plain `<` (a here-doc `<<`, here-string `<<<`, `<&`, `<>`
    or a process substitution `<(`), or when the target is not a plain word (`$`, a backtick, or a leading
    `;&|<>()`), or is relative with cwd None. The tokens do not tell `-p 1 < f` from `-p 1< f`, so a digit word
    other than 0 before the `<` is read here as the descriptor it redirects, not stdin; other_readings gives
    check_command the reading where it is an argument."""
    path = inherited
    for i, t in enumerate(seg):
        if not t.startswith("<") or (i and seg[i - 1].isdigit() and seg[i - 1] != "0"):
            continue
        target = seg[i + 1] if t == "<" and i + 1 < len(seg) else ""
        plain = target and "$" not in target and "`" not in target and target[0] not in ";&|<>()"
        known = plain and (cwd is not None or os.path.isabs(os.path.expanduser(target)))
        path = resolve(target, cwd) if known else None
    return path
