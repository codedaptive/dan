import re
import shlex

from dan.hooks.words.shell_reader import ShellReader


def tokens(cmd: str, neutral: bool = False, literal: bool = False) -> list[str]:
    """The words of `cmd`, quotes removed. Join split openers before dropping known here-doc bodies, so `<<`
    in arithmetic or parameter spans cannot hide later commands. Drop comments, then remove remaining
    backslash-newlines outside quotes or inside double quotes, joining lines as the shell does
    (`r\\<newline>m` reads as `rm`; one in '...' or $'...', or after an escaped backslash, stays), and each other
    newline outside quotes reads as `;`, while one inside '...', "..." or $'...' stays a newline in its word. shlex
    groups a run of the characters ;&|<>() into one token; each `)` in such a run is cut out as a token of its own
    (`)>` gives `)`, `>`; `;)` gives `;`, `)`), so the redirects after a closing `)` are words of their own. `<(` and
    `>(` stay whole. A quoted empty word (`''`) stays a word, so the words after it keep their places. Raises
    ValueError for a line shlex cannot read: an unclosed quote, or a `$'...'` holding an escaped quote, which shlex
    does not model; or a here-doc opener the scan doubts whose opener tail leaves a quote open or whose kept text
    holds a quote or backtick. `neutral` masks all quoted and escaped pieces; `literal` masks single quotes,
    dollar-single quotes and escaped dollar signs and backticks outside double quotes."""
    cmd = ShellReader.lines(cmd)
    if neutral:
        cmd = ShellReader.PIECE.sub("x", cmd)
    elif literal:
        cmd = ShellReader.PIECE.sub(lambda m: "x" if m[0].startswith(("'", "$'", "\\$", "\\`")) else m[0], cmd)
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
