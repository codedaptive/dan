import re
import shlex

from zone_guard.drop_comments import drop_comments

# ---------------------------------------------------------------- shell parsing

# A here-doc: `<<` or `<<-`, its delimiter bare, quoted or after a backslash (`<<\EOF`), the rest of that line, then
# the body up to the line holding the delimiter alone. The lookahead keeps `<<\'EOF'` out: there the quote is a word.
_HEREDOC = re.compile(
    r"<<-?\s*(?:\\(?=[A-Za-z_]))?(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S
)


def _strip_heredocs(cmd):
    return _HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], cmd)


def tokens(cmd):
    """The words of the command line `cmd`, quotes removed: heredoc bodies and comments (drop_comments) are dropped,
    a backslash-newline joins its lines and each other newline reads as `;`. shlex groups a run of the characters
    ;&|<>() into one token; each `)` in such a run is cut out as a token of its own (`)>` gives `)`, `>`; `;)` gives
    `;`, `)`), so the redirects after a closing `)` are words of their own. `<(` and `>(` stay whole. A quoted empty
    word (`''`) stays a word, so the words after it keep their places."""
    cmd = drop_comments(_strip_heredocs(cmd)).replace("\\\n", " ").replace("\n", " ; ")
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    # re.split leaves an empty piece before or after a `)` at an edge of the run; only those pieces are dropped.
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
