import os
import re


def _redirect(t):
    """True for a token split_redirects reads as a redirect when a digit stands before it."""
    return bool(re.fullmatch(r"&?>{1,2}[|&]?", t)) or t.startswith("<")


def _digits_moved(seg):
    """`seg` with each bare digit word right before a redirect moved after the redirect and its target, so
    split_redirects keeps it as an argument and stdin_file sees the redirect alone; None when there is none."""
    out, i = [], 0
    while i < len(seg):
        if seg[i].isdigit() and i + 1 < len(seg) and _redirect(seg[i + 1]):
            out += [*seg[i + 1:i + 3], seg[i]]
            i += 3
        else:
            out.append(seg[i])
            i += 1
    return out if out != seg else None


def other_readings(seg, stdin, piped):
    """The (segment, stdin) pairs check_command judges besides `seg` with the inherited `stdin`, each one that could
    be what the shell runs; a refusal under any of them is a refusal.
    - The tokens do not tell `patch -p 1 < d` from `patch -p 1< d`: split_redirects reads a digit before a redirect
      as its descriptor, which drops -p's count and the stdin file, so a segment running patch is also read with
      each such digit as an argument (_digits_moved). Other commands are not: their checks do not hang on it, and
      reading `make x 2>&1` as `make x 2` would refuse a target `2`.
    - `piped`: the segment is one of several in a nested command line (bash -c, eval, env -S, sudo -s), where a pipe
      may replace the inherited stdin, so it is also read with stdin unknown (None)."""
    moved = _digits_moved(seg) if any(os.path.basename(t) == "patch" for t in seg) else None
    segs = [seg] + ([moved] if moved else [])
    stdins = [stdin, None] if piped and stdin is not None else [stdin]
    return [(s, i) for s in segs for i in stdins][1:]
