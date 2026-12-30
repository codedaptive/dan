from __future__ import annotations

from pathlib import Path

from dan.landing.shared.records import read_record
from dan.ports.files import Files


def request_record(files: Files, wo_dir: Path, zone: str, wo: str) -> tuple[Path, dict] | None:
    if wo in ("", ".", "..") or set(wo) & {"/", "\\", ":", "\0"}:
        return None
    live = wo_dir / f"{wo}.json"
    missing = object()
    for path in (live, live.with_suffix(".retired.json"), live.with_suffix(".landed.json")):
        try:
            if files.is_link(path):
                return None
            record = read_record(files, path, missing)
        except (OSError, ValueError):
            return None
        if record is missing:
            continue
        if not isinstance(record, dict) or not record.get("joined"):
            return None
        if (record.get("zone"), record.get("wo")) != (zone, wo):
            return None
        return path, record
    return None
