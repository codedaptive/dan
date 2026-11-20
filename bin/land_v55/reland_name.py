from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reland_name(team: Team, zone: str, orig: str) -> str | None:
    """The work order name for bringing orig back in zone, or None when an open or landed record already holds it: a
    v2-reland-* record whose reland_of is orig, or one named v2-reland-<zone>-<orig[:8]> (the step's earlier naming).
    The name is v2-reland-<zone>-<n>, n the smallest number no record has, so no commit id reaches the landing's
    subject."""
    wo_dir = team.dir / "wo"
    if any(p.name.startswith(f"v2-reland-{zone}-{orig[:8]}.") or host.json.loads(p.read_text()).get("reland_of") == orig
           for p in wo_dir.glob("v2-reland-*.json") if not p.name.endswith(".retired.json")):
        return None
    n = 1
    while any((wo_dir / f"v2-reland-{zone}-{n}{end}").exists() for end in (".json", ".landed.json", ".retired.json")):
        n += 1
    return f"v2-reland-{zone}-{n}"
