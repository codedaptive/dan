import re

# A brace pair the shell expands: a list (`{a,b}`) or a sequence (`{1..3}`) inside. `{1}`, `@{u}` and `HEAD@{1}`
# (git's reflog and upstream syntax) hold neither, so the shell leaves them as they are.
_BRACES = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")


def shell_rewrites(word):
    """Whether the shell may rewrite `word` before the program reads it, so the guard cannot know what it becomes: it
    holds `$` or a backtick (expansion, substitution), `*` or `?` (a glob), a `[` with a `]` after it (a glob
    bracket), a brace pair holding a `,` or `..` (brace expansion, `g{i,}t`), or it starts with `=` (zsh's `=git`, the
    path of git). tokens() hands the guard words with their quotes removed, so a quoted one counts too: an
    over-refusal. A lone `[` (the test command) or `{` is literal and does not count. A leading `~` does not count
    either: it rewrites only the home folder in front of a path, never the name a command, subcommand or bookmark
    reads as."""
    if any(c in word for c in "$`*?") or word.startswith("=") or _BRACES.search(word):
        return True
    return "[" in word and "]" in word[word.index("[") + 1:]
