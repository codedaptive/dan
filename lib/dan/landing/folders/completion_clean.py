from __future__ import annotations

from pathlib import Path

from dan.landing.folders.make_target import make_target
from dan.landing.shared.records import save_record
from dan.landing.shared.zone_mk import zone_mk
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def completion_clean(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> bool:
    """Clean a request folder about to be removed, and save the result in the folder's live or retired record. A
    failed or absent target is one stderr line. False means the folder must be kept."""
    row = rec["make_clean"] = _clean(ports, tree)
    live = team.wo_file(rec["wo"])
    path = next((p for p in (live, live.with_suffix(".retired.json")) if ports.files.exists(p)), None)
    if path:
        save_record(ports, path, rec)
    if row["exit"] == 0:
        return True
    ports.emit(f"kept {rec['wo']}: make clean {_failure(row)}", file=ports.stderr())
    return False


def _clean(ports: LandingPorts, tree: Path) -> dict:
    """The folder's own `make clean` when it has a root makefile, else the tool checkout's zone-clean."""
    if any(ports.files.exists(tree / name) for name in ("GNUmakefile", "makefile", "Makefile")):
        return make_target(ports, tree, "clean")
    tool_mk = zone_mk(ports)
    args = ("-C", str(tree), "-f", str(tool_mk), "zone-clean")
    if not ports.files.exists(tool_mk):
        return {"ran": False, "exit": None, "bytes": 0, "absent": True, "command": ["make", *args]}
    return make_target(ports, tree, *args)


def _failure(row: dict) -> str:
    if "error" in row:
        return f"could not run: {row['error']}"
    return "absent" if "absent" in row else f"exited {row['exit']}"
