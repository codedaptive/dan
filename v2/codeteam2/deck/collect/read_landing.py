"""read_landing: a team's landing summary, read from land's record files under <root>/land."""
import json
import re
from pathlib import Path

from .landing_summary import landing_summary


def _object(path):
    """The JSON object in path, or None when it cannot be read or is not one."""
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _rows(path):
    """The JSON object lines of path; a missing file gives none and a bad line is skipped."""
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return [row for row in rows if isinstance(row, dict)]


def _safe(wo):
    """land's file name for a wo's review record: every character outside [A-Za-z0-9._-] becomes "_"."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", wo)


def read_landing(land_dir, running, now) -> dict | None:
    """landing_summary of land_dir's queue/*.json entries, reviews/<wo>.json records, landed.log and
    v55-published.jsonl, with running the wos of the batch running now; None when land_dir is not a folder. When
    queue/ cannot be listed, review_waiting and held are None. Nothing is created."""
    land = Path(land_dir)
    if not land.is_dir():
        return None
    try:
        # iterdir, not glob: glob answers an unreadable folder with no files instead of an error.
        files = sorted(p for p in (land / "queue").iterdir() if p.suffix == ".json")
    except OSError:
        files = None
    entries = list(filter(None, map(_object, files or ())))
    wos = {wo for e in entries for wo in e.get("wos") or () if isinstance(wo, str)}
    reviews = {wo: rec for wo in wos if (rec := _object(land / "reviews" / f"{_safe(wo)}.json"))}
    summary = landing_summary(entries, reviews, _rows(land / "landed.log"), _rows(land / "v55-published.jsonl"),
                              running, now)
    if files is None:
        summary.update(review_waiting=None, held=None)
    return summary
