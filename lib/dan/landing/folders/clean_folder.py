from __future__ import annotations

import json
from pathlib import Path

from dan.landing.shared.commands import die
from dan.landing.shared.records import save_record
from dan.landing.shared.run_make import run_make
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def clean_folder(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> None:
    """Run `make zone-clean` in the request folder tree before its removal and set rec["clean"] to its exit.

    A failed clean prints make's output, saves "clean" alone on the request's stored record (the live one, else the
    retired one, else none) and dies with the folder kept."""
    result = run_make(ports, tree, "zone-clean", f"ZONE_ROOT={tree}")
    rec["clean"] = {"exit": result.returncode}
    if not result.returncode:
        return
    live = team.wo_file(rec["wo"])
    for path in (live, live.with_suffix(".retired.json")):
        if ports.files.exists(path):
            save_record(ports, path, json.loads(ports.files.read_text(path)) | {"clean": rec["clean"]})
            break
    ports.emit(f"{result.text()}{result.error_text()}".rstrip(), file=ports.stderr())
    die(ports, f"{rec['wo']}: make zone-clean exited {result.returncode} in {tree}; folder kept")
