"""A new queued job for a `job submit` of the worktree root with options o. Its "record" is the test record's path,
or None on a ccjin team (jin_team), whose receipts are the record (SPEC-build-job-exit §3)."""
from dan.paths.env_name import env_name
from dan.paths.worktree import worktree_team
from pathlib import Path

from dan.zone.ports import local_time
from dan.zone.is_listing_run import is_listing_run
from dan.zone.jin_team import jin_team
from dan.zone.record_listing_path import record_listing_path
from dan.zone.record_path import record_path


def new_job(root, o, *, ports):
    path = record_listing_path if is_listing_run(ports.env) else record_path
    return {
        "ticket": f"{local_time(ports.clock).strftime('%Y%m%d-%H%M%S')}-{ports.nonce(3)}",
        "kind": "run", "class": o["class"], "key": o["key"], "command": o["cmd"],
        "worktree": str(root), "env": dict(ports.env),
        "team": worktree_team(root),
        "session": ports.env.get(env_name("CODETEAM_SESSION")) or None,
        "submitted": ports.clock.now(), "started": None, "finished": None, "pid": None, "state": "queued",
        "submitter": ports.pid if o["wait"] is not None else None,
        "record": None if jin_team(ports.env, ports=ports) else str(path(root, o["key"])), "cost": None,
        "estimated_start": None, "position": None,
        "warm_lock": None if ports.env.get(env_name("CODETEAM_WARMING")) else str(Path(ports.git.git_dir(str(root))) / "codeteam-warm.lock"),
        "test_flags": o["flags"], "tool": str(ports.root / "bin" / "zone-tool"), "record_mtime": None,
        "exit": None, "result": None, "reason": None, "fallback": False,
    }
