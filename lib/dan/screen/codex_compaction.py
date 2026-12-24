from ._box_top import _box_top
from .plain import plain

_MARKERS = ("• Compacting context", "• Context compacted")


def codex_compaction(text: str) -> str | None:
    plains = [plain(line) for line in text.splitlines()]
    end = _box_top(plains)
    if end is None:
        return None
    for line in reversed(plains[:end]):
        stripped = line.strip()
        if stripped.startswith(_MARKERS):
            return stripped.removeprefix("•").strip()
    return None
