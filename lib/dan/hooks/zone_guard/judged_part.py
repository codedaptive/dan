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
    """When a `#` starts a comment in `line` (_comment): the text judged in its place, and whether that text is
    judged as it stands. A ` ; ` or newline after the `#` (the outer tokens() makes each newline ` ; `) ends the
    comment, and the shell runs the lines after it: then `line` with each comment taken out up to its end, judged as
    it stands, so check_command reads those lines rather than one comment to the end. With neither, the part before
    the `#`, read again by judged_part. None when no `#` starts a comment."""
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
    """The judged part of an unreadable `line` with no comment: None (data) when it holds no ` ; `: the shell fails
    to parse that line before it runs any of it (`echo first; echo "a`, `the lane's report #18292`). With one (a
    newline the outer tokens() made ` ; `, or a typed one), the shell runs the lines before the one it cannot parse
    (`git branch -D zone/x` then `echo "a`), so the text before the quote that never closes is judged, the word
    `filler` (inner_git's INPUT) appended; all of it when every quote closes."""
    if " ; " not in line:
        return None
    start = None
    for i, c in enumerate(line):
        if start is None and c in "'\"":
            start = i
        elif start is not None and c == line[start]:
            start = None
    return line if start is None else f"{line[:start]} {filler}"


def judged_part(line, filler):
    """The part of inner_git's re-fed argument `line` judged as a line, or None when none is. With a `$'`, with which
    bash may read a line where tokens() fails (`$'a\\'b'`), all of it: check_command judges it whole, and refuses it
    when tokens() cannot read it. Else a `#` that starts a comment (a word start, no quote open) cuts it (_cut):
    with a ` ; ` or newline after it, the whole line is judged, its comments taken out, since tokens() would read
    the rest of the line as one comment. Else, with a backslash, all of it, as with a `$'`. Else, with a comment and
    no end after it, the line is judged as it stands when tokens() reads it, else the part before the `#` is judged
    by these rules (`git branch -D zone/x # it's`). A `#` in an open quote or inside a word is data. Else all of it
    when tokens() reads it, and _before_quote's part when not: data with no ` ; `, the text before the quote that
    never closes with one."""
    if "$'" in line:
        return line
    cut = _cut(line)
    if cut and cut[1]:
        return cut[0]
    if "\\" in line:
        return line
    try:
        tokens(line)
        return line
    except ValueError:
        pass
    return judged_part(cut[0], filler) if cut else _before_quote(line, filler)
