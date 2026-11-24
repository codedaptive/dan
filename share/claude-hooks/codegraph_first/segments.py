import shlex

from zone_guard.strip_prefix import strip_prefix

# Prefixes strip_prefix leaves in place: builtin runs the next word as the command, and a lone -i is the flag of a
# wrapper this hook looks past.
_MORE = ("builtin", "-i")


def _bare(words):
    """(words, lines): words without their VAR= and wrapper prefixes, and the command lines a wrapper hands to a
    shell (env -S, sudo/doas -s, sudo -i, su -c, dash -c) or runs (xargs, find -exec, flock, watch, setsid, script, ...)
    with the words after them. strip_prefix's " cwd" (env -C, sudo -D, -i, -R) is ignored: this hook judges a search by
    its pattern and paths, not by the folder it runs in."""
    while True:
        envs, words = strip_prefix(words)
        lines = [envs[k] for k in (" split", " shell") if k in envs]
        if lines:
            return [], [" ".join([line, *map(shlex.quote, words)]) for line in lines]
        if not words or words[0] not in _MORE:
            return words, []
        words = words[1:]


def segments(cmd):
    """[(words, piped)] for each simple command in cmd, with its prefixes dropped through zone_guard's strip_prefix,
    so a sudo-, doas- or env-wrapped search is judged like the bare one and both hooks read one wrapper list. A
    command line a wrapper runs is split into its own segments, piped when the wrapper's segment is."""
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return []
    out, cur, piped = [], [], False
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
        words, lines = _bare(words)
        if words:
            res.append((words, piped))
        res += [(w, p or piped) for line in lines for w, p in segments(line)]
    return res
