"""A folder zone's own checks at a level, read from its check files (folder_zone_checks)."""
import os
import tomllib
from pathlib import Path

from dan.zone.storage import is_file, walk


def folder_zone_checks(root: Path, path: str, level: str, lanes: list[dict], *, ports) -> list[str]:
    """The ids of the `[[check]]` entries of level in the jin.toml files at or under path (relative to root), less
    those under another lane's path nested strictly inside it (SPEC-tatertot-stage5 §1, "A folder zone's own
    checks"): another zone's checks may cover this zone's files, so a selection by path or cover takes in theirs. A
    lane without a path, or at ".", is the root itself and is never nested. Dot folders are skipped. path's own
    jin.toml comes first, then the others in sorted order of their paths. [] when none declares a check of level."""
    top = os.path.normpath(path)
    nested = {os.path.normpath(lane.get("path", ".")) for lane in lanes} - {top, "."}
    if top != ".":
        nested = {lane for lane in nested if lane.startswith(top + os.sep)}
    base = Path(root, top)
    found = []
    for folder, dirs, files in walk(base, ports=ports):
        here = os.path.normpath(os.path.join(top, os.path.relpath(folder, base)))
        dirs[:] = [d for d in dirs if not d.startswith(".") and os.path.normpath(os.path.join(here, d)) not in nested]
        if "jin.toml" in files and folder != str(base):
            found.append(os.path.relpath(os.path.join(folder, "jin.toml"), base))
    own = base / "jin.toml"
    ids = []
    for file in ([own] if is_file(own, ports=ports) else []) + [base / rel for rel in sorted(found)]:
        checks = tomllib.loads(ports.files.read_text(file)).get("check", [])
        ids += [check["id"] for check in checks if check.get("level") == level]
    return ids
