import os
from pathlib import Path

from buildq.runner.swap_fraction import swap_fraction


def read_swap() -> float:
    """The swap used fraction. CODETEAM_BUILDQ_LOAD_FILE stands in for the machine: its second whitespace-separated
    word is the fraction, 0.0 when absent; its first word is ignored. An unreadable file or a fraction that is not a
    number falls back to swap_fraction()."""
    path = os.environ.get("CODETEAM_BUILDQ_LOAD_FILE")
    if path:
        try:
            words = Path(os.path.expanduser(path)).read_text().split()
            return float(words[1]) if len(words) > 1 else 0.0
        except (OSError, ValueError):
            pass
    return swap_fraction()
