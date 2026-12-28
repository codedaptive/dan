"""request_age_lines: the REBASED and OLD LEAD patrol lines, each check failing on its own."""
from collections.abc import Sequence, Set
from pathlib import Path

from dan.patrol.lead_start import lead_start
from dan.patrol.request_rebases import request_rebases


def request_age_lines(files, land_dir: Path, records: Sequence[dict], st: dict, now: float,
                      held: Set[str]) -> list[str]:
    try:
        rebases = request_rebases(files, land_dir, records, held)
    except Exception:
        rebases = []
    try:
        leads = lead_start(files, records, st, now, held)
    except Exception:
        leads = []
    return rebases + leads
