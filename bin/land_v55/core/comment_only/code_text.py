# code_text: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def code_text(path: str, text: str) -> str | None:
    """The file's text with its comments out, by its language; None when there is no rule for it or the text does not
    read as that language (such a file is never comment-only: it counts as code)."""
    rule = COMMENT_RULES.get(Path(path).suffix)
    if rule is None:
        return None
    try:
        return rule(text)
    except (ValueError, SyntaxError, tokenize.TokenError, IndexError):
        return None
