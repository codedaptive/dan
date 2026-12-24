import json
from collections.abc import Callable
from pathlib import Path

from dan.ports.files import Files
from dan.runtime.check_team.seat_extras import seat_extras
from dan.runtime.check_team.seat_skills import seat_skills
from dan.runtime.memory_plugin_installed import memory_plugin_installed


def seat_rows(
    files: Files, home: Path, claude: Path, seats: Callable[[Path], list[tuple[str, Path]]], manifest: Path,
) -> list[tuple[bool | None, str, str]]:
    try:
        locations = seats(manifest)
    except SystemExit as e:
        return [(False, f"seats: {e.code}", "fix the manifest")]
    memory = memory_plugin_installed(files, home)
    catalog = claude / "catalog.json"
    named = json.loads(files.read_text(catalog))["files"] if files.exists(catalog) else None
    shipped = named.get("skills", []) if named is not None else []
    rows: list[tuple[bool | None, str, str]] = []
    for seat, cwd in locations:
        findings, can_scan = seat_skills(files, seat, cwd, memory, shipped)
        if can_scan and named is not None:
            findings.extend(seat_extras(files, seat, cwd, named, memory))
        rows.extend(findings or [(True, f"seat {seat}: all shipped skills installed", "")])
    return rows
