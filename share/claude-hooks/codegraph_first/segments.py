import re
import shlex


def segments(cmd):
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return []
    out, cur, piped, prev = [], [], False, None
    for t in toks:
        if t and set(t) <= set(";&|()"):
            if cur:
                out.append((cur, piped))
            piped = t == "|"
            cur = []
        else:
            cur.append(t)
    if cur:
        out.append((cur, piped))
    res = []
    for words, piped in out:
        while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
            words = words[1:]
        while words and words[0] in ("command", "builtin", "time", "nice", "caffeinate", "-i", "env", "xargs"):
            words = words[1:]
        if words:
            res.append((words, piped))
    return res
