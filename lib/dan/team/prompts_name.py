"""Match work-order names against helper prompt texts."""
import re
from collections.abc import Iterable, Sequence


def prompts_name(texts: Iterable[str], names: Sequence[str]) -> bool:
    """Whether any prompt text names one of `names`.
    A name counts only at a name boundary: no character of [A-Za-z0-9._-] before it, and after it end of text, a
    character outside [A-Za-z0-9._-], or a `.` followed by end of text or a character outside [A-Za-z0-9._-]. So
    ".../x-2" and ".../x.y" do not name ".../x", while ".../x." ending a sentence and ".../x/notes.md" (a `/` is a
    boundary) do."""
    if not names:
        return False
    named = re.compile(
        r"(?<![A-Za-z0-9._-])(?:" + "|".join(map(re.escape, names)) + r")(?![A-Za-z0-9_-])(?!\.[A-Za-z0-9._-])")
    return any(named.search(text) for text in texts)
