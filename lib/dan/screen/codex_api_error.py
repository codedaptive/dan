from ._box_top import _box_top
from .plain import plain


def codex_api_error(text: str) -> str | None:
    """The ■ line that ends Codex's last turn, marker removed; None for an interruption, no box or no such line."""
    plains = [plain(line) for line in text.splitlines()]
    top = _box_top(plains)
    if top is None:
        return None
    last = next((line.strip() for line in reversed(plains[:top]) if line.strip()), "")
    if not last.startswith("■"):
        return None
    error = last.lstrip("■ ")
    return None if error.startswith("Conversation interrupted") else error[:200]
