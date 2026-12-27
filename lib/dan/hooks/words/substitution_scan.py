import re

from dan.hooks.words.arithmetic_span import arithmetic_span
from dan.hooks.words.backtick_span import backtick_span
from dan.hooks.words.brace_span import brace_span
from dan.hooks.words.dollar_span import dollar_span
from dan.hooks.words.pending_bodies import pending_bodies
from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.words.span_memo import SpanMemo
from dan.hooks.words.tokens import _HEREDOC

# An unquoted one of these puts the next character at a word start, where a `#` starts a comment (drop_comments'
# word breaks).
_BREAKS = frozenset(" \t\n;&")
# `case` as a whole word where a command starts in a $( ) span: after its `(`, a `;`, `&`, `|`, newline or `(`, or a
# keyword, `!` or `{`, blanks skipped. Its `)` patterns would close the span early, so such a span is not read.
_CASE = re.compile(r"(?<![^\s;&|()<>])case(?![^\s;&|()<>])")
_COMMAND_START = re.compile(rf"(?:\A|[;&|\n(]|(?<![^\s;&|()<>])(?:{'|'.join(sorted(KEYWORDS))}|!|\{{))[ \t]*\Z")


class SubstitutionScan:
    """The reader behind substitutions(): the line `cmd` and the index `i` it has read to."""

    def __init__(self, cmd):
        self.cmd, self.i = cmd, 0
        self.heredocs = []
        self.joins = True
        self.steps: list[tuple[int, int]] = []
        self.reads, self.newlines = SpanMemo(), 0

    def code(self, nested):
        """Spans in shell code from self.i: to the end of the text, or (nested) past the `)` closing a $( ) span."""
        found, depth, start, span = [], 0, True, self.i
        while self.i < len(self.cmd):
            self.glue()
            c = self.cmd[self.i]
            if start and c == "#":
                end = self.cmd.find("\n", self.i)
                self.i = end if end >= 0 else len(self.cmd)
                continue
            start = c in _BREAKS
            got = self._step(nested)
            if got is not None:
                found += got
                continue
            depth = self._paren(c, depth, span) if nested else 0
            self.i += 1
            if depth < 0:
                return found
        if nested or self.heredocs:
            raise ValueError("a $( ) span never closes" if nested else "a here-doc's line ends inside a quote")
        return found

    def _step(self, nested):
        offset = self.i
        self.newlines += self.cmd[offset] == "\n"
        step = next((s for p, s in _CODE if self.cmd.startswith(p, offset)), None)
        got = step(self, False) if step else None
        if got and not nested:
            self.steps.append((offset, len(got)))
        return got

    def _paren(self, c, depth, span):
        """The paren depth inside the $( ) span starting at `span` after the character c at self.i, -1 at its
        closing `)`."""
        if _CASE.match(self.cmd, self.i) and _COMMAND_START.search(self.cmd[span:self.i]):
            raise ValueError("a $( ) span runs `case`")
        return depth + (c == "(") - (c == ")")

    def glue(self):
        """Joins a backslash-newline right after a `$`, `<` or `(` at self.i or self.i + 1, as bash does before
        reading `$(`, `$((`, `${`, `$'` or `<<` (in double quotes too). A join drops only the
        kept reads that start before it."""
        for k in (1, 2):
            while self.joins and self.cmd[self.i + k - 1:self.i + k] in ("$", "<", "(") and \
                    self.cmd.startswith("\\\n", self.i + k):
                self.cmd = self.cmd[:self.i + k] + self.cmd[self.i + k + 2:]
                self.reads.cut(len(self.cmd), self.i + k)

    def expansion(self, dq):
        """The spans of the expansion at self.i (and self.i past it), or None when none starts there."""
        step = next((s for p, s in _EXPANSIONS if self.cmd.startswith(p, self.i)), None)
        return step(self, dq) if step else None

    def expansions(self, end, closer, dq):
        """Spans in text where only expansions count (double quotes, a here-doc body), up to index end (None: the
        end of the text) or `closer`."""
        found = []
        while self.i < (len(self.cmd) if end is None else end) and self.cmd[self.i] != closer:
            self.glue()
            got = self.expansion(dq)
            found += [] if got is None else got
            self.i += got is None
        return found

    def heredoc_start(self, _dq):
        """Past `<<<`, or past `<<`, keeping its here-doc pending until its line's newline. Raises ValueError for a
        `<<` that _HEREDOC cannot place (no delimiter word it reads, or no line ending the body)."""
        if self.cmd.startswith("<<<", self.i):
            self.i += 3
            return []
        m = _HEREDOC.match(self.cmd, self.i)
        if m is None:
            raise ValueError("a here-doc the guard cannot place")
        literal = bool(m["quote"]) or "\\" in self.cmd[m.start():m.start("word")]
        self.heredocs.append((self.i, m["word"], literal, bool(m["dash"])))
        self.i += 2
        return []

    def dollar(self, dq):
        return dollar_span(self, dq, subshell=True)

    def arithmetic(self, dq):
        return arithmetic_span(self, self.i + 2, dq)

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
        found = self.expansions(None, '"', True)
        self.i += self.i < len(self.cmd)
        return found

    def escape(self, _dq):
        self.i += 2
        return []


_EXPANSIONS = (
    ("\\", SubstitutionScan.escape), ("$(", dollar_span), ("${", brace_span), ("`", backtick_span),
)
_CODE = (
    ("\n", pending_bodies), ("$'", SubstitutionScan.quoted), ("'", SubstitutionScan.quoted),
    ('"', SubstitutionScan.double), ("<<", SubstitutionScan.heredoc_start), ("((", SubstitutionScan.arithmetic),
    *_EXPANSIONS,
)
