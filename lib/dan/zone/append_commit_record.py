"""Log one run's result at its commit in this worktree's private commit log."""
import json
from pathlib import Path

from dan.zone.constants import PASSING
from dan.zone.record_path import record_path
from dan.zone.storage import locked


def append_commit_record(root: Path, key: str, rec: dict, answered: bool = False, *, ports) -> None:
    if rec["commit"] is None:
        return
    entry = {field: rec[field] for field in ("commit", "clean", "group", "result", "time")}
    entry.update(key=key, exit=rec.get("exit", 0 if rec["result"] in PASSING else 1),
                 record=record_path(root, key).name)
    if answered:
        entry["answered"] = True
    # Different keys can finish together; keep their JSON lines separate in this worktree's private log.
    path = Path(ports.git.git_dir(str(root))) / "zone-test-commits.jsonl"
    with locked(path, mode=0o666, ports=ports):
        ports.files.append(path, json.dumps(entry) + "\n")
