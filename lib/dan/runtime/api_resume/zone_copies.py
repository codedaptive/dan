from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from dan.ports.session import Session

_UNSET = "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"


def zone_copies(session: Session, t, lines: Callable[..., list[str]]) -> tuple[list[str], str]:
    """(branches, note) for branch_leftovers: the branch each zone last landed on, sorted, when [land] zone_remote does
    not hold it at the SHA <root>/land/landed.log records. note says why nothing was checked, else it is empty."""
    remote = (t.m.get("land") or {}).get("zone_remote")
    if not remote:
        return [], _UNSET
    landings = _last_landings(session.ports.files, Path(t.root) / "land" / "landed.log")
    if not landings:
        return [], ""
    listed = lines("ls-remote", remote, *sorted({ref for ref, _ in landings}))
    held = {ref: sha for sha, ref in map(str.split, listed)}
    return sorted({ref.removeprefix("refs/heads/") for ref, sha in landings if held.get(ref) != sha}), ""


def _last_landings(files, log: Path) -> list[tuple[str, str]]:
    """The (ref, sha) of each zone's last landing row in log."""
    if not files.exists(log):
        return []
    last = {}
    for line in files.read_text(log).splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("landed", "zone", "ref", "sha")):
            last[row["zone"]] = (row["ref"], row["sha"])
    return list(last.values())
