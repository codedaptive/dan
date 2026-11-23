from zone_guard.segments import segments


def piped_segments(toks):
    """For each segment segments(toks) returns, in order, whether a pipe feeds it: a `|` or `|&` (a separator token
    holding a `|` that is not part of `||`, as in `|(` or `)|`) stands among the separators between it and the
    segment before, so `a | ( b )` and a pipe at a line's end (tokens reads the newline as `;`) count. A token is a
    separator when segments() drops it (segments([t]) is empty), which keeps the two aligned, empty segments
    skipped alike. A pipe into a brace group or subshell feeds every command in it, and the tokens do not show
    where the group ends, so once a pipe is seen every later segment of the line is marked (`a | { b; c; }` marks b
    and c, and `a | b; c` marks c too, which over-judges only)."""
    out, pipe, inside = [], False, False
    for t in toks:
        if not segments([t]):
            pipe, inside = pipe or "|" in t.replace("||", ""), False
        elif not inside:
            out.append(pipe)
            inside = True
    return out
