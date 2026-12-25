"""The landing tool's open work-order records (land/wo/<wo>.json), read once for the patrol's checks."""
import json
from pathlib import Path

from dan.model.records import Request
from dan.policy.joined import joined
from dan.team.entries import entries


def work_order_records(files, land_dir) -> list[Request]:
    """Each land_dir/wo/*.json record, in file-name order, that is a JSON object whose "tree", "zone" and "wo" are all
    strings, so its readers can use them as a path and names without checking. Joined, landed and retired records are left out,
    as are unreadable files, bad JSON and any other record; no wo folder gives []."""
    out = []
    for f in sorted(entries(files, Path(land_dir, "wo"), "*.json")):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = json.loads(files.read_text(f))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or joined(rec):
            continue
        if all(isinstance(rec.get(k), str) for k in ("tree", "zone", "wo")):
            out.append(rec)
    return out
