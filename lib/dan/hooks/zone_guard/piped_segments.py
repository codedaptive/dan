from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.strip_keywords import strip_keywords

# What piped_segments gives as the source of a pipe fed by something it cannot name as one segment: a separator stands
# right before the pipe (a group's `}` or `)`, so several commands feed it) or the line starts with the pipe.
UNKNOWN = "unknown"

# The reserved words that open a compound command (bash(1), Compound Commands): a `;` inside one does not end the
# pipeline that feeds it, so a pipe into one feeds every command in it, as a pipe into a group does.
_COMPOUND = frozenset({"if", "while", "until", "for", "case", "select"})


class _Feeds:
    """The pipes in force while piped_segments walks a line: `pending`, the source of a pipe whose segment has not
    started; `loose`, whether a pipeline-ending separator came while it was pending; `live`, the source of the pipe
    that fed the current pipeline's latest segment; `grouped`, the sources of pipes that fed a group, a compound
    command, a `$(` or backtick substitution or a `<(` or `>(` process substitution, kept to the line's end."""

    def __init__(self):
        self.pending, self.loose, self.live, self.grouped = None, False, [], []

    def separator(self, t, prev, count):
        """Takes in the separator token `t`, `prev` the token before it and `count` the segments started so far. `;`,
        `&`, `&&` and `||` end the pipeline, so `live` is cleared. A real pipe is never followed by `&`, `&&`, `||` or
        a written `;`, and tokens() reads a newline, which a pipe continues across, as `;` too; so one of them while a
        pipe is pending makes it `loose`: the `|` was a newline-continued pipe or a quoted `"|"` or `\\|`, a word that
        tokens() reads as a pipe, and its source is kept but its segment keeps the inherited stdin. A pipe sets
        `pending`; an opening `(` or `{` while a pipe is pending makes it a group's feed, and a `(` right after a
        `$` opens a substitution (substitution())."""
        if "(" in t and prev is not None and prev.endswith("$"):
            self.substitution()
        core = t.replace("||", ";").replace("|&", "|")
        if ";" in core or "&" in core:
            self.live, self.loose = [], self.pending is not None
        if "|" in core:
            word_before = t.startswith("|") and prev is not None and bool(segments([prev]))
            self.pending, self.loose, self.live = (count - 1 if word_before else UNKNOWN), False, []
        if ("(" in t or t == "{") and self.pending is not None and self.pending not in self.grouped:
            self.grouped.append(self.pending)

    def substitution(self):
        """A `$(`, backtick, `<(` or `>(` substitution opens in the current segment: its commands read the stdin of
        that segment, so the `live` sources join `grouped`, which keeps them past the `;`, `&`, `&&` or `||` inside
        it."""
        self.grouped.extend(s for s in self.live if s not in self.grouped)

    def word(self, t, count):
        """Takes in the word token `t` of segment `count - 1`. A backtick in it, or an end in `<(` or `>(`, opens a
        substitution (substitution()). A `|` or `|&` before that `<(` or `>(` (`a |<(b)`, one word that segments()
        keeps in a's segment) pipes that segment into the substitution, so its index joins `grouped`."""
        process = t.endswith(("<(", ">("))
        if process and "|" in t[:-2].replace("||", "") and count - 1 not in self.grouped:
            self.grouped.append(count - 1)
        if process or "`" in t:
            self.substitution()

    def segment(self, seg):
        """The (sources, direct) of the segment `seg` starting now: direct when a pending pipe that is not `loose`
        feeds it, its sources the pending pipe's (else `live`), then each of `grouped` not already listed."""
        direct = self.pending is not None and not self.loose
        if self.pending is not None:
            self.live, self.pending, self.loose = [self.pending], None, False
            lead = seg[:len(seg) - len(strip_keywords(seg)) + 1]
            if _COMPOUND & set(lead) and self.live[0] not in self.grouped:
                self.grouped.append(self.live[0])
        return self.live + [g for g in self.grouped if g not in self.live], direct


def piped_segments(toks):
    """For each segment segments(toks) returns, in order, (sources, direct): the sources of the pipes that feed it or
    may, and whether a pipe feeds it directly. A pipe is a `|` or `|&` (a separator token holding a `|` that is not
    part of `||`, as in `|(`), so `a | ( b )` and a pipe at a line's end (tokens reads the newline as `;`) count. Its
    source is the index of the segment the token right before the pipe belongs to, when that token is a word and the
    pipe starts its own token; else UNKNOWN (`{ a; b; } | c` and `( a )| c`). A token is a separator when segments()
    drops it (segments([t]) is empty), which keeps the two aligned, empty segments skipped alike.
    A pipe feeds directly the segment right after it (past any `!`, `{` or `(`), unless `;`, `&`, `&&` or `||`
    stands between them (_Feeds.separator: a newline-continued pipe or a quoted `"|"`), when that segment keeps the
    pipe's source but is not direct, which over-judges only. Later segments of its pipeline, after `{`, `(`, `!`, `)`
    or `}` tokens, keep its source but are not direct, and `;`, `&`, `&&` and `||` end the pipeline, so `a | b; c`
    leaves c unfed. A pipe into a brace group, a subshell or a compound command (_COMPOUND)
    feeds every command in it; brackets are not matched (tokens are quote-stripped, so `echo ")"` would read as a
    closer), so its source stays on every later segment of the line, not direct: `a | { b; c; }; d` marks c and d
    with a's source, which over-judges d only. A `$(` or backtick substitution or a `<(` or `>(` process substitution
    (a word ending in `<(` or `>(`) opened in a pipe-fed segment does the same (_Feeds.substitution):
    `a | echo $(b; c); d` marks c and d with a's source, not direct. A pipe glued to a process substitution
    (`a |<(b; c)`) stays inside a's segment, so a's index is the source of the later segments (_Feeds.word)."""
    feeds, segs, out, inside, prev = _Feeds(), segments(toks), [], False, None
    for t in toks:
        if not segments([t]):
            feeds.separator(t, prev, len(out))
            inside = False
        else:
            if not inside:
                out.append(feeds.segment(segs[len(out)]))
                inside = True
            feeds.word(t, len(out))
        prev = t
    return out
