"""load_private_terms: reads a private-terms list (one regex per line, `#` comments, a line ending in two spaces and
`(i)` matches in any case)."""
import re
from pathlib import Path

CASE_FLAG = "  (i)"


def load_private_terms(path: str | Path) -> list[tuple[str, re.Pattern]]:
    """Returns (the line as written, its compiled pattern) for each term line."""
    terms = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.endswith(CASE_FLAG):
            terms.append((line, re.compile(line[: -len(CASE_FLAG)], re.IGNORECASE)))
        else:
            terms.append((line, re.compile(line)))
    return terms
