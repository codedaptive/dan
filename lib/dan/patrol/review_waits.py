"""review_waits: Stage 3 reviews asked for long ago and still not answered, grouped by reviewer."""
import json
from pathlib import Path

from dan.patrol.quiet_wakes import quiet_wakes
from dan.patrol.work_order_records import work_order_records
from dan.team.entries import entries
from dan.timefmt.epoch import iso_epoch

REVIEW_WAIT_H = 2       # a Stage 3 review asked for this long ago and still not answered (Bob, Q-53 (a), #3848)


def review_rows(files, land_dir):
    """Yield each readable review with its filename for legacy rows missing a work order."""
    for path in sorted(entries(files, Path(land_dir, "reviews"), "*.json")):
        try:
            row = json.loads(files.read_text(path))
        except (OSError, ValueError):
            continue
        if isinstance(row, dict):
            yield path, row


def _waiting(files, land_dir, now, hours):
    """(asked, wo, requested, pending reviewers) for each Stage 3 review in land/reviews/ still pending, asked for
    more than `hours` ago. An unreadable row is skipped."""
    for f, row in review_rows(files, land_dir):
        try:
            if row.get("stage") != 3 or row.get("state") != "pending" or not row.get("requested"):
                continue
            asked = iso_epoch(row["requested"])
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        if now - asked < hours * 3600:
            continue
        who = [n for n, r in (row.get("reviewers") or {}).items() if r == "pending"]
        yield asked, row.get("wo", f.stem), row["requested"], who


def review_waits(files, land_dir, now, manifest, hours=REVIEW_WAIT_H) -> list[dict]:
    """One row per reviewer with Stage 3 reviews waiting on it, sorted by reviewer: how many ("n"), the oldest's
    work order ("wo"), its request time ("requested", as written), its age in hours ("hours") and the patrol's
    line, which points at `codeteam-land <manifest> queue --waiting-on <reviewer>` for the list. When the oldest's
    open work-order record (land_dir/wo/) is held (codeteam-land wo-hold), the line names what ends the hold:
    ", held: <because>"."""
    held = {r["wo"]: r["held"].get("because") for r in work_order_records(files, land_dir) if isinstance(r.get("held"), dict)}
    by = {}
    for asked, wo, requested, who in _waiting(files, land_dir, now, hours):
        for reviewer in who:
            by.setdefault(reviewer, []).append((asked, wo, requested))
    out = []
    for reviewer in sorted(by):
        asked, wo, requested = min(by[reviewer])
        n, age = len(by[reviewer]), now - asked
        out.append({"reviewer": reviewer, "n": n, "wo": wo, "requested": requested, "hours": age / 3600,
                    "line": f"REVIEWS WAITING: {n} for {reviewer}, oldest {wo} {int(age // 3600)} h"
                            + (quiet_wakes(f", held: {held[wo]}") if wo in held else "") + "; "
                            f"list: codeteam-land {manifest} queue --waiting-on {reviewer}"})
    return out
