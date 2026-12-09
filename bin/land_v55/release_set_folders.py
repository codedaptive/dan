from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def release_set_folders(team: Team, name: str, records: list[dict]) -> None:
    """Take the request records that carry v55_set == name out of the landing set when the set ends (cmd_set); held
    records too. Each such record loses v55_set, partners and merge_parents and is saved, with one line; its folder,
    a git work tree, is not touched."""
    for rec in records:
        if rec.get("v55_set") != name:
            continue
        for key in ("v55_set", "partners", "merge_parents"):
            rec.pop(key, None)
        team.save_wo(rec)
        print(f"set {name}: {rec['wo']} taken out of the set")
