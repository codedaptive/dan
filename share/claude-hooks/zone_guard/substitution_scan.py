import re

from zone_guard.heredoc_bodies import heredoc_bodies
from zone_guard.tokens import _HEREDOC

# An unquoted one of these puts the next character at a word start, where a `#` starts a comment (drop_comments'
# word breaks).
_BREAKS = frozenset(" \t\n;&")
# `case` as a whole unquoted word: its `)` patterns would close a $( ) span early, so such a span is not read.
_CASE = re.compile(r"(?<![^\s;&|()<>])case(?![^\s;&|()<>])")
# A backslash in a backtick span is removed before these; inside double quotes before `"` too.
_BACKTICK_ESCAPES = {False: "$`\\", True: "$`\\\""}
# `<<`, an optional `-` and blanks, then a delimiter's first character: a here-doc, whether or not it ends.
_DELIMITER = re.compile(r"<<-?[ \t]*[A-Za-z_'\"\\]")


class SubstitutionScan:
    """The reader behind substitutions(): the line `cmd` and the index `i` it has read to."""

    def __init__(self, cmd):
        self.cmd, self.i = cmd, 0
        self.heredocs = []      # (index of the newline its body follows, its _HEREDOC match), pending on this line

    def code(self, nested):
        """Spans in shell code from self.i: to the end of the text, or (nested) past the `)` closing a $( ) span."""
        cmd, found, depth, start = self.cmd, [], 0, not nested
        while self.i < len(cmd):
            c = cmd[self.i]
            if start and c == "#":
                end = cmd.find("\n", self.i)
                self.i = end if end >= 0 else len(cmd)
                continue
            start = c in _BREAKS
            if c == "\n" and self.heredocs:
                found += self._bodies()
                continue
            step = next((s for p, s in _CODE if cmd.startswith(p, self.i)), None)
            if step:
                found += step(self, False)
                continue
            depth = self._paren(c, depth) if nested else 0
            self.i += 1
            if depth < 0:
                return found
        if nested or self.heredocs:
            raise ValueError("a $( ) span never closes" if nested else "a here-doc's line ends inside a quote")
        return found

    def _paren(self, c, depth):
        """The paren depth inside a $( ) span after the character c at self.i, -1 at its closing `)`."""
        if _CASE.match(self.cmd, self.i):
            raise ValueError("a $( ) span holds `case`")
        return depth + (c == "(") - (c == ")")

    def expansions(self, end, closer, dq):
        """Spans in text where only expansions count (double quotes, a here-doc body), up to index end or `closer`."""
        found = []
        while self.i < end and self.cmd[self.i] != closer:
            step = next((s for p, s in _EXPANSIONS if self.cmd.startswith(p, self.i)), None)
            if step:
                found += step(self, dq)
            else:
                self.i += 1
        return found

    def _bodies(self):
        """At the newline the pending here-docs' bodies follow: the spans of each body whose delimiter is unquoted,
        in order, and self.i past the last delimiter line. Raises ValueError when their line ended inside a quote or a body
        has no closing delimiter line."""
        if any(line_end != self.i for line_end, _ in self.heredocs):
            raise ValueError("a here-doc's line ends inside a quote")
        bodies, after = heredoc_bodies(self.cmd, self.i, [m for _, m in self.heredocs])
        self.heredocs, found = [], []
        for start, end, literal in bodies:
            self.i = start
            found += [] if literal else self.expansions(end, None, True)
        self.i = after
        return found

    def heredoc_start(self, _dq):
        """Past `<<<`, or past `<<`, keeping each here-doc of a line pending until its newline. Raises ValueError for
        a `<<` and delimiter with no closing delimiter line: the shell would read the rest of the input as its body."""
        if self.cmd.startswith("<<<", self.i):
            self.i += 3
            return []
        m = _HEREDOC.match(self.cmd, self.i)
        if m:
            self.heredocs.append((self.cmd.find("\n", self.i), m))
        elif _DELIMITER.match(self.cmd, self.i):
            raise ValueError("a here-doc never ends")
        self.i += 2
        return []

    def dollar(self, _dq):
        start = self.i = self.i + 2
        self.code(nested=True)
        return [self.cmd[start:self.i - 1]]

    def arithmetic(self, dq):
        """Spans inside `$((`, up to the `))` that closes it, its parens counted."""
        self.i, found, depth = self.i + 3, [], 2
        while depth:
            if self.i >= len(self.cmd):
                raise ValueError("a $(( span never closes")
            step = next((s for p, s in _EXPANSIONS if self.cmd.startswith(p, self.i)), None)
            if step:
                found += step(self, dq)
                continue
            depth += (self.cmd[self.i] == "(") - (self.cmd[self.i] == ")")
            self.i += 1
        return found

    def backtick(self, dq):
        """The text of the backtick span at self.i, its escapes removed, and self.i past its closing backtick."""
        cmd, out, j = self.cmd, [], self.i + 1
        while j < len(cmd) and cmd[j] != "`":
            if cmd[j] == "\\" and j + 1 < len(cmd):
                out.append(cmd[j + 1] if cmd[j + 1] in _BACKTICK_ESCAPES[dq] else cmd[j:j + 2])
                j += 2
            else:
                out.append(cmd[j])
                j += 1
        if j >= len(cmd):
            raise ValueError("a backtick span never closes")
        self.i = j + 1
        return ["".join(out)]

    def quoted(self, _dq):
        """Past a '...' or $'...' quote (backslash escapes in the second); to the end of the text if it never closes."""
        ansi = self.cmd[self.i] == "$"
        j = self.i + 1 + ansi
        while j < len(self.cmd) and self.cmd[j] != "'":
            j += 2 if ansi and self.cmd[j] == "\\" else 1
        self.i = min(j + 1, len(self.cmd))
        return []

    def double(self, _dq):
        self.i += 1
        found = self.expansions(len(self.cmd), '"', True)
        self.i += self.i < len(self.cmd)
        return found

    def escape(self, _dq):
        self.i += 2
        return []


_EXPANSIONS = (("\\", SubstitutionScan.escape), ("$((", SubstitutionScan.arithmetic), ("$(", SubstitutionScan.dollar), ("`", SubstitutionScan.backtick))
_CODE = (("$'", SubstitutionScan.quoted), ("'", SubstitutionScan.quoted), ('"', SubstitutionScan.double), ("<<", SubstitutionScan.heredoc_start), *_EXPANSIONS)
