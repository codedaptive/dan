from pathlib import Path

from dan.zone.record_path import record_path


def record_listing_path(root: Path, key: str = "") -> Path:
    return record_path(root, key).with_suffix(".listing")
