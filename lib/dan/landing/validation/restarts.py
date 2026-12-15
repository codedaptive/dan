from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from dan.ports.files import Files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def buildq_restart_files(files, runs):
    """Names in diff order, including queue code outside the share import graph."""
    return [path for path in files if path in runs or path.startswith("bin/buildq/")
            or (path.startswith("lib/dan/buildq/") and path.endswith(".py"))]


def restart_targets(ports: LandingPorts, files: Iterable[str], root: Path | None = None) -> dict[str, bool]:
    """Restart running programs for changes to Dan, their source or their checkout-local dependencies.

    program_modules follows share imports and quoted module filenames. The prefixes below cover the
    retired session and core paths, the J6 loader, lane helpers and retired share/codeteam_jj_* paths.
    """
    root = ports.root if root is None else root
    files = set(files)
    # All three long-lived programs share lib/dan. program_modules follows only the old share/ names.
    if any(path.startswith("lib/dan/") and path.endswith(".py")
           and not path.startswith(("lib/dan/testing/", "lib/dan/layers")) for path in files):
        return {"loops": True, "runners": True, "buildq": True}
    # A promote can delete an input used by an already running, pre-migration service.
    retired_queue = {"share/codeteam_hang.py", "share/codeteam_job_port.py", "share/codeteam_team_slot.py",
                     "share/codeteam_job_team.py"}
    retired_runner = {"share/codeteam_tm.py", "share/codeteam_jj.py", "share/codeteam_commit_of.py", "share/codeteam_stale_index_lock.py",
                      "share/codeteam_launchd.py", "share/codeteam_runner_jobs.py", "dan.review.finding_holds"}
    return {"loops": bool(files & {"bin/codeteam", "share/codeteam_launchd.py", "share/codeteam_runner_jobs.py",
                                   "share/codeteam_detached_wo_branches.py"}) or
                     any(path.startswith(("v2/codeteam2/", "v2/bin/", "bin/land_v55/session/",
                                          "share/codeteam_launchd_")) for path in files),
            # Older promoted revisions loaded the landing and history modules by path,
            # not by import lines. program_modules follows codeteam_* names only, so it misses the share/lane_* modules
            # the runners load; they are matched by prefix.
            "runners": bool(files & retired_runner) or bool(files & ports.program_modules(root, "bin/codeteam-land")) or
                       any(path.startswith(("bin/land_v55/", "share/codeteam_jj_", "share/lane_"))
                           for path in files),
            "buildq": bool(files & retired_queue) or bool(buildq_restart_files(
                files, ports.program_modules(root, "bin/codeteam-buildq")))}


def write_request(files: Files, path: Path, request: dict) -> None:
    temporary = path.with_suffix(".tmp")
    files.write_text(temporary, json.dumps(request) + "\n")
    files.move_atomic(temporary, path)


def own_checkout(ports: LandingPorts, team: Team) -> bool:
    return ports.files.resolve(team.repo) == ports.files.resolve(ports.root)
