"""Log one run's result at its commit in this worktree's private commit log."""
import fcntl
import json
from pathlib import Path

from zone_tool.cmd_test_status import PASSING
from zone_tool.git_dir import git_dir
from zone_tool.record_path import record_path


def append_commit_record(root: Path, key: str, rec: dict, answered: bool = False) -> None:
    if rec["commit"] is None:
        return
    entry = {field: rec[field] for field in ("commit", "clean", "group", "result", "time")}
    entry.update(key=key, exit=rec.get("exit", 0 if rec["result"] in PASSING else 1),
                 record=record_path(root, key).name)
    if answered:
        entry["answered"] = True
    # Different keys can finish together; keep their JSON lines separate in this worktree's private log.
    with (git_dir(root) / "zone-test-commits.jsonl").open("a") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        log.write(json.dumps(entry) + "\n")
