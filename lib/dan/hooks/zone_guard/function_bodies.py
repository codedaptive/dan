from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

# What tokens() gives after a function's name in `name()` or `name ()`, before its body.
_PARENS = ["(", ")"]


def function_bodies(toks):
    """For each segment segments(toks) returns, in order, whether it stands at or after the line's first shell
    function definition: a word followed by the tokens `(` and `)` (`f() { ...; }`, `f () ( ... )`, and zsh's
    `f() cmd`, whose body is one command with no brackets), or a segment led by the word `function` once strip_keywords has run (`function f { ...; }`). The shell runs a
    function's body with whatever stdin each call gets (a pipe, a `< file`), which the guard cannot read, so these
    segments may run under any stdin. Brackets are not matched (tokens are quote-stripped, so `echo ")"` would read as
    a closer), so every segment from that definition to the line's end is marked. A token is a separator when
    segments() drops it (segments([t]) is empty), which keeps the list aligned with segments(toks)."""
    segs, out, inside, found = segments(toks), [], False, False
    for i, t in enumerate(toks):
        if not segments([t]):
            inside = False
            continue
        if not inside:
            found = found or strip_keywords(segs[len(out)])[:1] == ["function"]
            out.append(found)
            inside = True
        if toks[i + 1:i + 3] == _PARENS:
            found = out[-1] = True
    return out
