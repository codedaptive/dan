"""ledger_rows: the rows of one lane's ledger file."""
import errno
from pathlib import Path

from dan.policy.ledger import parse_rows


def ledger_rows(files, led: Path, *, strict: bool = False) -> list[list[str]]:
    """The ledger's rows: lines that split on '·' into exactly three stripped parts. A missing or unreadable ledger
    has none; when strict, only a missing one has none and any other OSError raises."""
    try:
        return parse_rows(files.read_text(led, errors="ignore"))
    except OSError as e:
        if strict and e.errno not in (errno.ENOENT, errno.ENOTDIR):
            raise
        return []
