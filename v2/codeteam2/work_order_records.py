"""The landing tool's open work-order records (land/wo/<wo>.json), read once for the patrol's checks (D590)."""
import json
from pathlib import Path


def work_order_records(land_dir) -> list[dict]:
    """Each land_dir/wo/*.json record, in file-name order, that is a JSON object naming "tree", "zone" and "wo".
    Landed and retired records, unreadable files and bad JSON are left out; no wo folder gives []."""
    out = []
    for f in sorted(Path(land_dir, "wo").glob("*.json")):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and {"tree", "zone", "wo"} <= rec.keys():
            out.append(rec)
    return out
