"""request_rebases: request folders rebased 3 or more times."""
import json
from collections.abc import Iterable, Set
from pathlib import Path


def _carried_rows(files, path: Path) -> int:
    count = 0
    try:
        for line in files.read_bytes(path).split(b"\n"):
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(row, dict) and "carried_from" in row:
                count += 1
    except (OSError, ValueError):
        return 0
    return count


def request_rebases(files, land_dir: Path, records: Iterable[dict], held: Set[str] = frozenset()) -> list[str]:
    flags = []
    for rec in records:
        try:
            zone, wo = rec["zone"], rec["wo"]
            if zone in held:
                continue
            rebases = rec.get("rebases")
            if max(rebases if isinstance(rebases, int) else 0,
                   _carried_rows(files, Path(land_dir) / "checks" / f"{wo}.jsonl")) >= 3:
                flags.append(f"{zone}: REBASED {wo} 3+ times")
        except (KeyError, TypeError, ValueError, RecursionError):
            continue
    return flags
