def shell_rewrites(word):
    """Whether the shell may rewrite `word` before the program reads it, so the guard cannot know what it becomes: it
    holds `$` or a backtick (expansion, substitution), `*` or `?` (a glob), a `[` with a `]` after it (a glob
    bracket), a `{` with a `}` after it (brace expansion, `g{i,}t`), or it starts with `=` (zsh's `=git`, the path
    of git). tokens() hands the guard words with their quotes removed, so a quoted one counts too: an over-refusal.
    A lone `[` (the test command) or `{` is literal and does not count. A leading `~` does not count either: it
    rewrites only the home folder in front of a path, never the name a command, subcommand or bookmark reads as."""
    if any(c in word for c in "$`*?") or word.startswith("="):
        return True
    return any(o in word and c in word[word.index(o) + 1:] for o, c in ("[]", "{}"))
