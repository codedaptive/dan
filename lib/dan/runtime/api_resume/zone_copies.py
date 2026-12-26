from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.paths.landed_checkpoints import landed_checkpoints
from dan.ports.session import Session

_UNSET = "zone copies on GitHub not checked: [land] zone_remote is not set in the manifest"


def zone_copies(session: Session, t, lines: Callable[..., list[str]]) -> tuple[list[str], str]:
    remote = (t.m.get("land") or {}).get("zone_remote")
    if not remote:
        return [], _UNSET
    landings = landed_checkpoints(session.ports.files, Path(t.root) / "land")
    if not landings:
        return [], ""
    listed = lines("ls-remote", remote, *sorted({ref for ref, _ in landings}))
    held = {ref: sha for sha, ref in map(str.split, listed)}
    return sorted({ref.removeprefix("refs/heads/") for ref, sha in landings if held.get(ref) != sha}), ""
