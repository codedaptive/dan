"""Read a zone run's skipped test count."""
from dan.zone.skipped_count import skipped_count


def record_skipped(rec: dict) -> int:
    """Use the saved count, falling back to the tail only for older records."""
    if "skipped" in rec:
        return rec["skipped"]
    return skipped_count(rec.get("tail") or [])
