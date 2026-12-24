from ._is_rule import _is_rule

CODEX_PROMPT = "›"


def _box_top(plains: list[str]) -> int | None:
    """Index of the top rule of the last Codex input box in the plain lines, or None when there is no box."""
    for i in range(len(plains) - 1, 0, -1):
        if plains[i].lstrip().startswith(CODEX_PROMPT) and _is_rule(plains[i - 1]):
            return i - 1
    return None
