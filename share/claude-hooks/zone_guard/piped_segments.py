from zone_guard.segments import segments

# What piped_segments gives a segment whose pipe is fed by something it cannot name as one segment: a separator stands
# right before the pipe (a group's `}` or `)`, so several commands feed it) or the line starts with the pipe.
UNKNOWN = "unknown"


def piped_segments(toks):
    """For each segment segments(toks) returns, in order, what feeds it through a pipe: None when no pipe stands
    earlier in the line, else the latest such pipe's source. A pipe is a `|` or `|&` (a separator token holding a `|`
    that is not part of `||`, as in `|(` or `)|`), so `a | ( b )` and a pipe at a line's end (tokens reads the
    newline as `;`) count. Its source is the index of the segment the token right before the pipe belongs to, when
    that token is a word and the pipe starts its own token; else UNKNOWN (`{ a; b; } | c` and `( a )| c`). A token
    is a separator when segments() drops it (segments([t]) is empty), which keeps the two aligned, empty segments
    skipped alike. A pipe into a brace group or subshell feeds every command in it, and this does not track where
    the group ends, so once a pipe is seen every later segment of the line is marked with its source (`a | { b; c; }`
    marks b and c, and `a | b; c` marks c too, which over-judges only)."""
    out, source, inside, prev = [], None, False, None
    for t in toks:
        if not segments([t]):
            if "|" in t.replace("||", ""):
                word_before = t.startswith("|") and prev is not None and bool(segments([prev]))
                source = len(out) - 1 if word_before else UNKNOWN
            inside = False
        elif not inside:
            out.append(source)
            inside = True
        prev = t
    return out
