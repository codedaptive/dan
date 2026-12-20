def unplaced_word(word: str) -> bool:
    """Whether the folder word `word` is one the guard cannot place as written: it holds `$` or a backtick, a
    pattern or brace the shell expands first (`*`, `?`, `[`, `{`), or starts with a `~` form other than `~` and
    `~/` (`~-`, `~+`, `~N`, `~user`)."""
    tilde = word.startswith("~") and word != "~" and not word.startswith("~/")
    return tilde or any(c in word for c in "$`*?[{")
