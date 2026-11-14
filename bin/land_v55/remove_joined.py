from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_joined(team: Team, zone: str, cfg: Path) -> None:
    """Remove the zone's joined request folders and retire their records; a folder with uncommitted work stays,
    and a record that vanishes or is torn as it is read is skipped. A JjError from remove_folder stops the pass,
    naming the work order, and leaves its record live."""
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        # Safe to skip: other zones' zits, folder-remove and wo-retire retire records without this zone's lock, and a
        # join writes its record after it leaves it; a skipped record that is joined stays for the next pass.
        try:
            rec = host.json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            continue
        if rec.get("zone") != zone or "workspace" not in rec or "joined" not in rec:
            continue
        if host.uncommitted(rec):
            print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
            continue
        try:
            host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
        except host.codeteam_jj.JjError as e:
            raise host.codeteam_jj.JjError(f"{rec['wo']}: {e}") from e
        host.retire_request(team, rec, "zit")
