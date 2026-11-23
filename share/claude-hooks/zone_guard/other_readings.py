import os
import re


def _redirect(t):
    """True for a token split_redirects reads as one redirect operator, `&?>{1,2}[|&]?` or any token starting with
    `<`; each takes the next token as its target."""
    return bool(re.fullmatch(r"&?>{1,2}[|&]?", t)) or t.startswith("<")


def other_readings(seg):
    """The readings of the segment `seg` that judge_segments judges besides `seg` itself; a refusal under any is a
    refusal. The tokens do not tell `patch -p 1 < d` from `patch -p 1< d`, and split_redirects drops a bare digit
    before any redirect as that redirect's descriptor, which can drop -p's count and hide the stdin redirect from
    stdin_file. So a segment running patch is also read as every token that is not a redirect operator or a
    redirect's target, bare digits kept in place as arguments, with the segment's last stdin redirect (its last token
    starting with `<`, whatever kind, and that token's target) put at the front, where no digit stands before it.
    Write redirects are left out of this reading; `seg` itself still judges their targets. Other commands get no
    other reading: their checks do not hang on a digit, and reading `make x 2>&1` as `make x 2` would refuse a
    target `2`. Empty when there is no other reading, or it is `seg` itself."""
    if not any(os.path.basename(t) == "patch" for t in seg):
        return []
    args, front, i = [], [], 0
    while i < len(seg):
        if _redirect(seg[i]):
            front = seg[i:i + 2] if seg[i].startswith("<") else front
            i += 2
        else:
            args.append(seg[i])
            i += 1
    return [front + args] if front + args != seg else []
