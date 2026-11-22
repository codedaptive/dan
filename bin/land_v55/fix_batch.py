"""fix_batch: one fix-forward record holds a zone's batched findings (spec v5.5 §9 step 7)."""
from __future__ import annotations

import json
from pathlib import Path

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fix_batch(team: Team, name: str, head: dict, fid: str) -> tuple[bool, Path]:
    """Add finding fid to the record team.dir/fix-forward/<name>.json ({**head, "fixes": [ids]}) and return whether
    fid starts the order, with the record's path. fid starts it when there is no record or none of the ids in it is
    still open in its findings file: the record is then reset to fixes [fid]; otherwise fid is appended. The read,
    the check and the write run under FindingsLock, so two filers cannot both start the order; the caller must not
    hold that lock."""
    path = team.dir / "fix-forward" / f"{name}.json"
    with host.FindingsLock(team):
        fixes = json.loads(path.read_text())["fixes"] if path.exists() else []
        starts = not any(_is_open(team, i) for i in fixes)
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({**head, "fixes": [fid] if starts else fixes + [fid]}, indent=2) + "\n")
    return starts, path


def _is_open(team: Team, fid: str) -> bool:
    """Whether finding fid (<feature>#<n>) is in state open in its feature's findings file."""
    return any(x["id"] == fid and x["state"] == "open" for x in host.load_findings(team, fid.rsplit("#", 1)[0]))
