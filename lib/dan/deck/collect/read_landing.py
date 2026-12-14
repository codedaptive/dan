"""read_landing: a team's landing summary, read from the record files in land's folder."""
import re
from pathlib import Path

from dan.transcripts.tail import parse_lines

from .entry_wos import entry_wos
from .landing_summary import landing_summary
from .read_state import read_state


def _rows(ports, path):
    """The JSON object lines of path; a missing file gives none and a bad line is skipped."""
    try:
        return parse_lines(ports.files.read_text(Path(path)))
    except OSError:
        return []


def _safe(wo):
    """land's file name for a wo's review record: every character outside [A-Za-z0-9._-] becomes "_"."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", wo)


def read_landing(ports, land_dir, running, now) -> dict | None:
    """landing_summary of land_dir's queue/*.json entries, reviews/<wo>.json records, landed.log and
    v55-published.jsonl, with running the wos of the team's batch running now; None when land_dir is not a folder. A
    damaged entry (its "wos" not a list of strings) has no review records read and is skipped by landing_summary.
    When queue/ cannot be listed, review_waiting and held are None. Nothing is created."""
    land = Path(land_dir)
    if not ports.files.is_dir(land):
        return None
    try:
        # iterdir, not glob: glob answers an unreadable folder with no files instead of an error.
        files = sorted(p for p in ((land / "queue" / name) for name in ports.files.list_folder(land / "queue")) if p.suffix == ".json")
    except OSError:
        files = None
    entries = list(filter(None, (read_state(ports, p) for p in files or ())))
    wos = {wo for e in entries for wo in entry_wos(e) or ()}
    reviews = {wo: rec for wo in wos if (rec := read_state(ports, land / "reviews" / f"{_safe(wo)}.json"))}
    summary = landing_summary(entries, reviews, _rows(ports, land / "landed.log"), _rows(ports, land / "v55-published.jsonl"),
                              running, now)
    if files is None:
        summary.update(review_waiting=None, held=None)
    return summary
