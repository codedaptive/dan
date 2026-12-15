from __future__ import annotations

import datetime as dt
import json

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stamp_name(ports: LandingPorts, team: Team, h: str, new: bool = False) -> str | None:
    """The docs stamp's work order name for the promotion h, or None when it has none and new is False.

    A promotion is named by date and sequence (docs-stamp-<date>-<n>), so no commit id reaches a public export through
    the stamp's name or commit message. The map in docs-stamp-names.json keeps each promotion's name, so a retry of the
    same promotion, on any later day, finds the stamp it cut. A promotion stamped under a docs-stamp-<h[:10]> name has a
    record of that name and keeps it. Called under stage7's Lock, so two promotions never take the same number."""
    path = team.dir / "docs-stamp-names.json"
    names = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else {}
    wo_dir = team.dir / "wo"
    hashed = f"docs-stamp-{h[:10]}"
    if h in names:
        return names[h]
    if ports.files.exists((wo_dir / f"{hashed}.json")) or ports.files.exists((wo_dir / f"{hashed}.landed.json")):
        return hashed
    if not new:
        return None
    date = dt.date.fromtimestamp(ports.clock.now()).isoformat()
    n = 1
    while f"docs-stamp-{date}-{n}" in names.values() or any(
        ports.files.exists((wo_dir / f"docs-stamp-{date}-{n}{end}"))
        for end in (".json", ".landed.json", ".retired.json")
    ):
        n += 1
    names[h] = f"docs-stamp-{date}-{n}"
    tmp = path.with_name(f"{path.name}.tmp")
    ports.files.write_text(tmp, json.dumps(names, indent=2) + "\n")
    ports.files.move_atomic(tmp, path)
    return names[h]


def reland_name(ports: LandingPorts, team: Team, zone: str, orig: str) -> str | None:
    """The work order name for bringing orig back in zone, or None when an open or landed record already holds it: a
    v2-reland-* record whose reland_of is orig, or one named v2-reland-<zone>-<orig[:8]> (the step's earlier naming).
    The name is v2-reland-<zone>-<n>, n the smallest number no record has, so no commit id reaches the landing's
    subject."""
    wo_dir = team.dir / "wo"
    if any(
        p.name.startswith(f"v2-reland-{zone}-{orig[:8]}.")
        or json.loads(ports.files.read_text(p)).get("reland_of") == orig
        for p in ports.files.glob(wo_dir, "v2-reland-*.json")
        if not p.name.endswith(".retired.json")
    ):
        return None
    n = 1
    while any(
        ports.files.exists((wo_dir / f"v2-reland-{zone}-{n}{end}"))
        for end in (".json", ".landed.json", ".retired.json")
    ):
        n += 1
    return f"v2-reland-{zone}-{n}"
