from dan.hooks.words.tokens import tokens

# The characters after which a `#` starts a word, and so a comment.
_WORD_START = " \t\n;&|()<>`"


def _comment(line):
    """The index of the `#` that starts a comment in `line`, read as bash reads quotes (single quotes literal, double
    quotes with backslash escapes, a backslash outside quotes escaping the next character): one at a word start (the
    start of `line`, or after a character of _WORD_START) with no quote open. None when there is none."""
    quote, start, i = None, True, 0
    while i < len(line):
        c = line[i]
        if quote:
            i += c == "\\" and quote == '"'
            quote = None if c == quote else quote
        elif c == "#" and start:
            return i
        elif c in "'\"":
            quote = c
        i += 1 + (c == "\\" and not quote)
        start = not quote and c in _WORD_START
    return None


def _cut(line):
    """`line` with its comments taken out, and whether a ` ; ` or newline ends the first one. Without such an end, the
    text is the part before the `#`. None when no `#` starts a comment."""
    cut = _comment(line)
    if cut is None:
        return None
    ends = [k for k in (line.find(" ; ", cut), line.find("\n", cut)) if k >= 0]
    if not ends:
        return line[:cut], False
    after = line[min(ends):]
    rest = _cut(after)
    return line[:cut] + (rest[0] if rest else after), True


def _before_quote(line, filler):
    """The judged part of an unreadable `line` with no comment: None (data) when it holds no ` ; ` and no newline: the
    shell fails to parse that line before it runs any of it (`echo first; echo "a`, `the lane's report #18292`). With
    a newline, the shell runs the lines before the one it cannot parse (`git branch -D zone/x` then `echo "a`), and a
    ` ; ` is judged alike, so the text before the quote that never closes is judged, the word `filler` (inner_git's
    INPUT) appended; all of it when every quote closes."""
    if " ; " not in line and "\n" not in line:
        return None
    start = None
    for i, c in enumerate(line):
        if start is None and c in "'\"":
            start = i
        elif start is not None and c == line[start]:
            start = None
    return line if start is None else f"{line[:start]} {filler}"


def judged_part(line, filler):
    """The part of inner_git's re-fed argument `line` judged as a line, or None when none is. A line with a `$'` is
    judged whole. A comment that a ` ; ` or newline ends is taken out first (_cut). Text tokens() reads is judged
    whole. Text it cannot read is judged up to the quote that never closes (_before_quote), or, when a comment runs to
    the end of the line, up to its `#`. Text is judged whole, and so refused when unreadable, when the line holds a
    backslash, or an ended comment and a ` ; ` or `<<`: there the open quote may be escaped, part of the comment, or
    left by a here-document tokens() took out, and the shell runs the lines after it."""
    if "$'" in line:
        return line
    cut = _cut(line)
    ended = cut is not None and cut[1]
    text = cut[0] if ended else line
    if "\\" in line or (ended and (" ; " in line or "<<" in line)):
        return text
    try:
        tokens(text)
        return text
    except ValueError:
        pass
    return judged_part(cut[0], filler) if cut and not ended else _before_quote(text, filler)
