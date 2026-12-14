import re

from dan.hooks.words.shell_text import code_only

# `git [options] commit`: the subcommand commit itself, never commit-tree or commit-graph. A rewrite of
# `git commit-tree <tree> -p <parent> -m ...` spliced the trailers into it and ran a porcelain commit under the
# session's name instead (Orc-Codegraph #4614, D549: an upstream PR lead's commit, then mirrored by the backup).
_COMMIT = r"\bgit\b(?:\s+(?:-C|-c)\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+commit(?![\w-])"
# ...where the shell runs it: at the start of the line or after a separator or `then`/`do`/`else`, past any
# VAR=value prefixes and a path to git. Searched in shell_text.code_only's copy, so a `git commit` in a heredoc body,
# a quoted string or a comment is text, not a command (D557: the rewrite spliced trailers into a Python comment a
# heredoc wrote, and into a message's words).
_RUNS = re.compile(r"(?:^|[;&|(\n{`]|\b(?:then|do|else)\b)\s*(?:[A-Za-z_]\w*=\S*\s+)*(?P<git>(?:[^\s;&|()<>]*/)?"
                  + _COMMIT + ")")


def running_commit(cmd):
    """The (start, end) in cmd of the first `git commit` the shell runs (_RUNS), or None."""
    m = _RUNS.search(code_only(cmd))
    return m.span("git") if m else None
