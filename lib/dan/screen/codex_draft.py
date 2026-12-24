from ._box_top import CODEX_PROMPT, _box_top
from ._is_rule import _is_rule
from .plain import plain
from .typed_text import typed_text

_PLACEHOLDER = "Ask Codex to do anything"


def codex_draft(text: str) -> str | None:
    """The unsent text in Codex's input box, "" when it is empty, or None when no box is on screen."""
    lines = text.splitlines()
    plains = [plain(x) for x in lines]
    top = _box_top(plains)
    if top is None:
        return None
    parts = []
    for j in range(top + 1, len(lines)):
        if _is_rule(plains[j]):
            break
        typed = typed_text(lines[j]).replace("\xa0", " ").strip()
        parts.append(typed.removeprefix(CODEX_PROMPT).strip() if j == top + 1 else typed)
    draft = " ".join(p for p in parts if p)
    return "" if draft == _PLACEHOLDER else draft
