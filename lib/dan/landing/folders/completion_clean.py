from __future__ import annotations

from pathlib import Path

from dan.landing.folders.changes import own_work_tree
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.make_target import make_target
from dan.landing.shared.records import save_record
from dan.landing.shared.zone_mk import zone_mk
from dan.paths.completion_clean_argv import completion_clean_argv
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def completion_clean(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> bool:
    """Clean a request folder about to be removed, and save the result in the folder's live or retired record. A
    refused, absent or failed clean prints the folder's one kept line to stderr, with the reason and the command that
    removes it, so callers print none. False means the folder must be kept."""
    row = rec["make_clean"] = _clean(ports, tree)
    live = team.wo_file(rec["wo"])
    path = next((p for p in (live, live.with_suffix(".retired.json")) if ports.files.exists(p)), None)
    if path:
        save_record(ports, path, rec)
    if row["exit"] == 0:
        return True
    ports.emit(kept_line(rec["wo"], f"make clean {_failure(row)}"), file=ports.stderr())
    return False


def _clean(ports: LandingPorts, tree: Path) -> dict:
    """The folder's own `make clean` when it has a root makefile, else the tool checkout's zone-clean. Refused, with
    no make run, when the folder is not its own work tree top: zone-clean would clean the repository around it."""
    own_makefile = any(ports.files.exists(tree / name) for name in ("GNUmakefile", "makefile", "Makefile"))
    argv = completion_clean_argv(tree, ports.here.parent, own_makefile)
    row = {"ran": False, "exit": None, "bytes": 0, "command": argv}
    if not own_work_tree(ports, tree):
        return row | {"refused": f"{tree} is not its own work tree top"}
    if not own_makefile and not ports.files.exists(zone_mk(ports)):
        return row | {"absent": True}
    return make_target(ports, tree, *argv[1:])


def _failure(row: dict) -> str:
    if "refused" in row:
        return f"refused: {row['refused']}"
    if "error" in row:
        return f"could not run: {row['error']}"
    return "absent" if "absent" in row else f"exited {row['exit']}"
