from collections.abc import Callable
from pathlib import Path

from dan.ports.files import Files


def make_seat_homes(
    files: Files, assistants: dict[str, dict], home_of: Callable[[str], Path], dry_run: bool
) -> list[str]:
    lines = []
    for name, row in assistants.items():
        if "home" not in row or row.get("external"):
            continue
        home = home_of(name)
        if files.exists(home):
            continue
        if dry_run:
            lines.append(f"{name}: would make {home}")
            continue
        files.ensure_folder(home)
        files.ensure_folder(home / "ledger")
        files.ensure_folder(home / "scratchpad")
        lines.append(f"{name}: made {home}")
    return lines
