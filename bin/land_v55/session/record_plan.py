from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

import json
import sys


def record_plan(tree: str, files: list[str]) -> bool:
    """Append one line, {"time": local time to the second, "files": files}, to tree's plan record, for G1's
    plan-check, and return True. A write that fails prints one line to stderr and returns False: the lookup goes on
    without the record."""
    path = host.plan_record_path(tree)
    try:
        with host.Path(path).open("a") as record:
            record.write(json.dumps({"time": host.datetime.now().astimezone().isoformat(timespec="seconds"), "files": files}) + "\n")
    except OSError as error:
        print(f"preflight-lookup: plan not recorded at {path}: {error}", file=sys.stderr)
        return False
    return True
