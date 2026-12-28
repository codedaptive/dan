from dan.zone.read_skipped_count import read_skipped_count


def record_skipped(rec: dict) -> int:
    return rec["skipped"] if "skipped" in rec else read_skipped_count(rec.get("tail") or [])
