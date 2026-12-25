"""The text of an exclude file once every wanted line is in it."""
from collections.abc import Iterable


def excluded_text(text: str, lines: Iterable[str], mark: str | None = None) -> str | None:
    """Text extended with each missing line, under a mark header when given, or None when nothing is missing."""
    present = set(text.splitlines())
    missing = [line for line in dict.fromkeys(lines) if line not in present]
    if not missing:
        return None
    if mark is not None and f"# {mark}" not in present:
        missing.insert(0, f"# {mark}")
    gap = "\n" if text and not text.endswith("\n") else ""
    return text + gap + "".join(f"{line}\n" for line in missing)
