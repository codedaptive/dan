"""sent_back_record: one sent-back/<change_id>.json record of the findings Kong sent back (SPEC v5.5 §7.3), parsed."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_record(path: Path) -> dict | None:
    """The record at path as parsed, or None when it cannot be read, is not JSON, or is malformed.

    The top-level fields are the latest round; "earlier", when present, lists the change's prior rounds oldest first.
    Well-formed: an object with str change_id, commit_id and zone and well-formed findings, and "earlier" absent or a
    list of objects each with str commit_id and zone and well-formed findings. Readers rely on every one of these
    fields, and send-back writes the record whole, so a malformed record counts as damaged, like non-JSON."""
    try:
        record = host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not (isinstance(record, dict) and isinstance(record.get("change_id"), str) and _round_well_formed(record)):
        return None
    earlier = record.get("earlier", [])
    if not (isinstance(earlier, list) and all(isinstance(r, dict) and _round_well_formed(r) for r in earlier)):
        return None
    return record


def _round_well_formed(round_: dict) -> bool:
    """Whether round_ has str commit_id and zone, and findings a list of objects each with a str where, a severity and
    a str what."""
    return (all(isinstance(round_.get(key), str) for key in ("commit_id", "zone"))
            and isinstance(round_.get("findings"), list)
            and all(isinstance(f, dict) and isinstance(f.get("where"), str) and "severity" in f
                    and isinstance(f.get("what"), str) for f in round_["findings"]))
