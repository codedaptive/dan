from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retire_request(team: Team, rec: dict, by: str) -> None:
    """Keep a removed request folder's record as <wo>.retired.json, naming the command that removed it."""
    rec["retired"] = host.now()
    rec["removed_by"] = by
    team.wo_file(rec["wo"]).with_suffix(".retired.json").write_text(host.json.dumps(rec, indent=1) + "\n")
    team.wo_file(rec["wo"]).unlink()
    print(f"removed request folder {rec['wo']} ({rec['workspace']})")
