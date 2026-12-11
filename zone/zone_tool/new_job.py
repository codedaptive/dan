"""A new queued job for a `job submit` of the worktree root with options o. Its "record" is the test record's path,
or None on a ccjin team (jin_team), whose receipts are the record (SPEC-build-job-exit §3)."""
import os
import secrets
import time
from pathlib import Path

from zone_tool.git_dir import git_dir
from zone_tool.jin_team import jin_team
from zone_tool.record_path import record_path


def new_job(root, o):
    return {
        "ticket": f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}",
        "kind": "run", "class": o["class"], "key": o["key"], "command": o["cmd"],
        "worktree": str(root), "env": dict(os.environ),
        "team": next((part for part in root.parts if part.startswith("team-")), None),
        "session": os.environ.get("CODETEAM_SESSION") or None,
        "submitted": time.time(), "started": None, "finished": None, "pid": None, "state": "queued",
        "record": None if jin_team(os.environ) else str(record_path(root, o["key"])), "cost": None,
        "estimated_start": None, "position": None,
        "warm_lock": None if os.environ.get("CODETEAM_WARMING") else str(git_dir(root) / "codeteam-warm.lock"),
        "test_flags": o["flags"], "tool": str(Path(__file__).resolve().parents[2] / "bin" / "zone-tool"), "record_mtime": None,
        "exit": None, "result": None, "reason": None, "fallback": False,
    }
