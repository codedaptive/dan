import json
from pathlib import Path


def landed_checkpoints(files, land_folder: Path) -> list[tuple[str, str]]:
    log = land_folder / "landed.log"
    if not files.exists(log):
        return []
    last = {}
    for line in files.read_text(log).splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("landed", "zone", "ref", "sha")):
            last[row["zone"]] = (row["ref"], row["sha"])
    return list(last.values())
