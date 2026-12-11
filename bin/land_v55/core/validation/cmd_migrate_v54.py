# cmd_migrate_v54: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_migrate_v54(team: Team, a) -> None:
    if team.lab:
        die("migrate-v54 is not for lab teams")
    if holders := integration_holders(team):
        die("landing or integration is checked out in " + ", ".join(holders))
    path = team.dir / "v54-move.json"
    with Lock(team):
        if path.exists():
            record = json.loads(path.read_text())
        else:
            if (team.dir / "promote.json").exists():
                die(f"finish the interrupted promotion first: codeteam-land {team.manifest} promote")
            if git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False).returncode == 0:
                die(f"{team.landing} already exists and was not created by migrate-v54")
            record = {"old_integration": out(team.repo, "rev-parse", team.integration),
                      "base": out(team.repo, "rev-parse", team.m.get("base", "main")), "started": now(), "done": []}
            save_record(path, record)
        migrate_v54_steps(team, path, record)
    print("migrate-v54 complete; recorded steps are settled")
