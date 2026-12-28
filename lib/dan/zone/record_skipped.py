"""Read a zone run's skipped test count."""
from dan.zone.read_skipped_count import read_skipped_count


def record_skipped(rec: dict) -> int:
    """Use the saved count, falling back to the tail only for older records."""
    if "skipped" in rec:
        return rec["skipped"]
    return read_skipped_count(rec.get("tail") or [])
