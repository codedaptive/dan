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
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST", "v5.4 backlog review per zone. Per SPEC v5.5 §9 step 7: "
                "comment and doc findings join the zone's docs-only work order, which you cut and land, except a doc "
                "finding in a docs/design/ or rules/ .md, which is one fix-forward for the file's owner; severity 3 "
                "code findings join the zone's fix-forward for the day and are never a fix-forward on its own; "
                "severity 1 and 2 code findings are one fix-forward each. Per zone: " + "; ".join(commands))
    for path, row in pending:
        row["requested"] = now()
        save_record(path, row)
