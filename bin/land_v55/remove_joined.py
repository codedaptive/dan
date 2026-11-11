from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_joined(team: Team, zone: str, cfg: Path) -> None:
    """Remove the zone's joined request folders and retire their records; a folder with uncommitted work stays."""
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        rec = host.json.loads(path.read_text())
        if rec.get("zone") != zone or "workspace" not in rec or "joined" not in rec:
            continue
        if host.uncommitted(rec):
            print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
            continue
        host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
        host.retire_request(team, rec, "zit")
