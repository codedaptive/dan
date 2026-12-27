"""Log one run's result at its commit in this worktree's private commit log."""
import errno
import json
import sys
from contextlib import ExitStack
from pathlib import Path

from dan.failures.bounded_lock import bounded_lock
from dan.paths.fault_log import fault_log_path
from dan.zone.constants import PASSING
from dan.zone.record_path import record_path
from dan.zone.wait_bound import wait_bound


def append_commit_record(root: Path, key: str, rec: dict, answered: bool = False, *, ports) -> None:
    if rec["commit"] is None:
        return
    entry = {field: rec[field] for field in ("commit", "clean", "group", "result", "time")}
    entry.update(key=key, exit=rec.get("exit", 0 if rec["result"] in PASSING else 1),
                 record=record_path(root, key).name)
    if answered:
        entry["answered"] = True
    path = Path(ports.git.git_dir(str(root))) / "zone-test-commits.jsonl"
    with ExitStack() as held:
        try:
            held.enter_context(bounded_lock(ports.files, ports.clock, path,
                                            bound=wait_bound(ports.env, files=ports.files),
                                            log=fault_log_path(ports.files.expanduser("~")), mode=0o666))
        except OSError as error:
            if error.errno != errno.ETIMEDOUT:
                raise
            entry.update(reason="lock-wait", detail="unlocked")
            ports.files.append(path, json.dumps(entry) + "\n")
            print(f"zone-tool: commit log written without its lock: {error}", file=sys.stderr)
            return
        ports.files.append(path, json.dumps(entry) + "\n")
