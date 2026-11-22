# move_backlog: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def move_backlog(team: Team, base: str, old: str) -> None:
    files = out(team.repo, "diff", "--name-only", base, old).splitlines()
    pending = []
    for zone in sorted(team.zones):
        if not touches_zone(team.zones, files, zone):
            continue
        path = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
        if not path.exists():
            save_record(path, {"zone": zone, "from": base, "to": old, "state": "pending", "requested": None})
        row = json.loads(path.read_text())
        if row.get("requested") is None:
            pending.append((path, row))
    if not pending:
        return
    commands = [f"zone {row['zone']}: " + shlex.join(["git", "-C", str(team.repo), "log", "--no-merges", "-p",
                f"{row['from']}..{row['to']}", "--", *team.zones[row["zone"]]]) +
                f"; codeteam-land {team.manifest} finding v54-backlog-{row['zone']} --zone {row['zone']} "
                "--where <file:line> --severity 1|2|3 --kind <kind> --what <text>; "
                f"codeteam-land {team.manifest} reviewed backlog-{row['zone']}" for _, row in pending]
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST", "v5.4 backlog review per zone (SPEC v5.5 §9 step 7: "
                "comment findings join the zone's docs-only work order; severity 3 code findings join the zone's "
                "fix-forward for the day; the rest, and any finding on a docs/design/ or rules/ .md, are one "
                "fix-forward each): " + "; ".join(commands))
    for path, row in pending:
        row["requested"] = now()
        save_record(path, row)
