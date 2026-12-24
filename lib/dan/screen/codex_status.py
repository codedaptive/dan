from ._box_top import _box_top
from .plain import plain


def codex_status(text: str) -> str | None:
    """The running-turn status line above the last Codex input box, bullet removed; None when idle or boxless."""
    plains = [plain(line) for line in text.splitlines()]
    end = _box_top(plains)
    if end is None:
        return None
    while end > 0 and not plains[end - 1].strip():
        end -= 1
    start = end
    while start > 0 and plains[start - 1].strip():
        start -= 1
    first = plains[start].strip() if start < end else ""
    if not first.startswith("•") or "esc to interrupt" not in first:
        return None
    return first.lstrip("• ")[:200]
