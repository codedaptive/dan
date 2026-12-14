"""comma_dir_refused: test-one's refusal of a DIR that lists paths with commas."""
import sys
from pathlib import Path


def comma_dir_refused(root: Path, target: str, *, ports) -> bool:
    """True, after one stderr line naming each comma-separated part to run on its own, when target holds a comma
    and is not an existing path under root; else False, printing nothing."""
    if "," not in target or ports.files.exists(root / target):
        return False
    parts = ", ".join(p.strip() for p in target.split(",") if p.strip())
    print(f"test-one: DIR takes one path; run each of {parts} on its own", file=sys.stderr)
    return True
