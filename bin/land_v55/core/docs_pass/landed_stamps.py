# landed_stamps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landed_stamps(team: Team) -> list[tuple[str, str]]:
    """(work order, tip) of every landed stamp, the newest landing first."""
    rows = []
    for f in (team.dir / "wo").glob("docs-stamp-*.landed.json"):
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("tip"):
            rows.append((rec.get("landed_at") or "", f.name[:-len(".landed.json")], rec["tip"]))
    return [(wo, tip) for _, wo, tip in sorted(rows, reverse=True)]
