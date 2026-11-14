from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_joined(team: Team, zone: str, cfg: Path) -> None:
    """Remove the zone's joined request folders and retire their records; a folder with uncommitted work stays,
    and a record that vanishes or is torn as it is read is skipped."""
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        # Safe to skip: a join writes its record after it leaves this zone's ZIT lock, so a record can change or be
        # retired as it is read here; a skipped record that is joined stays and is met again on the next pass.
        try:
            rec = host.json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            continue
        if rec.get("zone") != zone or "workspace" not in rec or "joined" not in rec:
            continue
        if host.uncommitted(rec):
            print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
            continue
        host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
        host.retire_request(team, rec, "zit")
